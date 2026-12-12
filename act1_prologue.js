/* Epiphany prologue, "Friday": the layoff at Halvorsen Stamping, played before the discovery (ACT1_STORY.md
 * section 14). Its own small runtime (window.EPIPHANY_PROLOGUE.create), because the garage and the discovery
 * runtime load only after it; it draws in the game's own scene and FP camera.
 * The lot and the entrance are epi-plant's (plant_3d.js, through __EPIPHANY__.plant); the press floor and the office
 * are epi-logic's stand-ins (prologue_standins.js) until epi-plant builds them. Both mount as { collision, spawn,
 * nodes, dispose } with the same node names. The player walks
 * with FP.setSpace and sits with FP.sitIn. The drive home is in the real car, on epi-plant's road east of the morning
 * lot, to the red light.
 * On by default (SIM.isPrologueEnabled()); localStorage epiphany_dev_prologue = "0" turns it off.
 */
(function () {
  "use strict";

  // Every space mounts through game.html's __EPIPHANY__.plant, which also calls FP.setSpace: epi-plant's model where
  // plant_3d.js has one, epi-logic's stand-in otherwise.
  // The drive home: cruise, then brake to stop cleanly before the stop line at the red light (meters, seconds).
  const CRUISE = 14, CRUISE_SEC = 14, BRAKE_SEC = 4, DRIVE_STOP_BACK = 6.5;
  // The physical press shift (Tim, 2026-12-11): brackets emerge from Press 4's die down a chute onto the belt;
  // load 5 into the parts box, grab the manual pallet jack, wheel the box to Staging, look up at the 9:00 clock,
  // and cut straight to the all-hands meeting.
  const PRESS_BRACKET_TARGET = 5;
  const BELT_SPACING = 0.44;
  const BELT_MIN_GAP = 0.42;
  const BELT_LEAD_STOP = -0.16;
  const BELT_SPEED = 0.46;
  const CHUTE_SLIDE_SEC = 0.55;
  const RAM_FALLBACK_PERIOD = 3.0;
  const isPress = function (id) { return id === "press"; };
  // Phases after the all-hands has been called: the crowd stands in the break area.
  const AFTER_CALL = ["all_hands", "follow", "take_envelope", "return_badge", "walk_out"];

  // ---------- Character Biomechanics Engine (MPFB2 identity-rest rig: +X left, +Y up, +Z forward) ----------
  const BIOMECH = (function () {
    const STRIDE_LEN = 1.22; // meters per full 2-step gait cycle (2 * PI rad)
    const STANCE_FRAC = 0.59; // 59% stance / 41% swing (normal human double-support gait)
    const HEEL_END = 0.08;    // heel rocker finishes flat-foot placement by 8% of cycle
    const PUSH_START = 0.38;  // heel begins lifting onto ball-of-foot rocker at 38% of cycle
    const MAX_TURN_RATE = 4.2; // rad/s grounded turning cap
    const ACCEL_SEC = 0.35;
    const DECEL_SEC = 0.32;

    // Canonical MPFB2 standing bind-pose calibration fallback (matches average worker_machinist/worker_mechanic).
    // Live characters compute exact per-side calibration from their own Three.js bind bones in dress().
    const DEFAULT_SIDE_CALIB = Object.freeze({
      L1: 0.450,
      L2: 0.470,
      hipRestY: 1.000,
      footRestY: 0.095,
      hipRestZ: -0.004,
      hipHalfX: 0.125,
      footLen: 0.155,
      heelLen: 0.055,
      thighRestPitch: 0.165, // +9.5 deg baked backward thigh pitch in MPFB2 standing bind pose
      shinRestPitch: 0.004,
      uaRestOut: 0.175,      // +10.0 deg baked outward upper-arm abduction
      uaRestPitch: -0.035,
      faRestPitch: 0.195,    // +11.2 deg baked forward forearm pitch
      faRestOut: 0.025,
      bakedElbowBend: 0.230
    });
    const DEFAULT_CALIB = Object.freeze({
      l: DEFAULT_SIDE_CALIB,
      r: DEFAULT_SIDE_CALIB,
      bodyScale: 1.0
    });

    function clamp(v, lo, hi) {
      if (!isFinite(v)) return lo;
      return v < lo ? lo : v > hi ? hi : v;
    }
    function wrapAngle(a) {
      if (!isFinite(a)) return 0;
      while (a > Math.PI) a -= 2 * Math.PI;
      while (a < -Math.PI) a += 2 * Math.PI;
      return a;
    }
    function smoothStep(a, b, x) {
      if (b <= a) return x >= b ? 1 : 0;
      const t = clamp((x - a) / (b - a), 0, 1);
      return t * t * (3 - 2 * t);
    }
    function hermite(p0, m0, p1, m1, t) {
      const t2 = t * t, t3 = t2 * t;
      return (2 * t3 - 3 * t2 + 1) * p0 + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * p1 + (t3 - t2) * m1;
    }
    function hashSeed(name, idx) {
      const s = String(name || "worker");
      let h = (idx || 0) * 2654435761;
      for (let i = 0; i < s.length; i++) h = ((h << 5) - h + s.charCodeAt(i)) | 0;
      return ((h >>> 0) % 10000) / 1000 + 0.73;
    }
    // Smooth grounded angular turning (never snaps instantaneously).
    function stepTurn(curYaw, targetYaw, dt, maxRate) {
      const d = wrapAngle(targetYaw - curYaw);
      const rate = maxRate || MAX_TURN_RATE;
      const stepDt = clamp(dt || 0, 0, 0.1);
      const speed = Math.min(rate, Math.abs(d) * 6.8 + 0.9);
      const maxStep = speed * stepDt;
      const delta = Math.abs(d) <= maxStep ? d : Math.sign(d) * maxStep;
      return { yaw: wrapAngle(curYaw + delta), err: wrapAngle(d - delta), turnRate: stepDt > 1e-5 ? delta / stepDt : 0 };
    }
    // Distance-locked stride phase increment: 2*PI rad per effective stride length moved.
    function advanceStridePhase(phase, distMoved, strideLenOverride) {
      const d = Math.max(0, isFinite(distMoved) ? distMoved : 0);
      const sl = (isFinite(strideLenOverride) && strideLenOverride > 0.5) ? strideLenOverride : STRIDE_LEN;
      return (isFinite(phase) ? phase : 0) + (d / sl) * Math.PI * 2;
    }
    // Measures exact per-side bind-pose leg & arm geometry from a Three.js figure at identity bone rotation.
    // Eliminates baked backward thigh tilt (knee hyperextension), contrapposto asymmetry, and outward arm splay.
    function calibrateSkeleton(g, THREE) {
      const b = g && g.userData && g.userData.bones;
      if (!b || !THREE || !b.upperleg01_l || !b.lowerleg01_l || !b.foot_l) return DEFAULT_CALIB;
      g.updateMatrixWorld(true);
      const invRoot = g.matrixWorld.clone().invert();
      const tmp = new THREE.Vector3();
      function localPos(bn) {
        if (!bn) return null;
        return bn.getWorldPosition(tmp).applyMatrix4(invRoot).clone();
      }
      function measureSide(sd) {
        const sgn = sd === "l" ? 1 : -1;
        const hip = localPos(b["upperleg01_" + sd]);
        const knee = localPos(b["lowerleg01_" + sd]);
        const foot = localPos(b["foot_" + sd]);
        const toe = localPos(b["toe1_1_" + sd]);
        const sh = localPos(b["upperarm01_" + sd]);
        const el = localPos(b["lowerarm01_" + sd]);
        const wr = localPos(b["wrist_" + sd]);
        if (!hip || !knee || !foot) return DEFAULT_SIDE_CALIB;
        const L1 = Math.hypot(knee.y - hip.y, knee.z - hip.z);
        const L2 = Math.hypot(foot.y - knee.y, foot.z - knee.z);
        const thighRestPitch = Math.atan2(-(knee.z - hip.z), -(knee.y - hip.y));
        const shinRestPitch = Math.atan2(-(foot.z - knee.z), -(foot.y - knee.y));
        const footLen = toe ? clamp(toe.z - foot.z, 0.115, 0.185) : 0.155;
        let uaRestOut = DEFAULT_SIDE_CALIB.uaRestOut;
        let uaRestPitch = DEFAULT_SIDE_CALIB.uaRestPitch;
        let faRestPitch = DEFAULT_SIDE_CALIB.faRestPitch;
        let faRestOut = DEFAULT_SIDE_CALIB.faRestOut;
        if (sh && el && wr) {
          uaRestOut = Math.atan2(sgn * (el.x - sh.x), -(el.y - sh.y));
          uaRestPitch = Math.atan2(el.z - sh.z, -(el.y - sh.y));
          faRestPitch = Math.atan2(wr.z - el.z, -(wr.y - el.y));
          faRestOut = Math.atan2(sgn * (wr.x - el.x), -(wr.y - el.y));
        }
        return {
          L1: clamp(L1, 0.34, 0.56),
          L2: clamp(L2, 0.34, 0.58),
          hipRestY: hip.y,
          footRestY: foot.y,
          hipRestZ: hip.z,
          hipHalfX: clamp(Math.abs(hip.x), 0.08, 0.18),
          footLen: footLen,
          heelLen: 0.055,
          thighRestPitch: thighRestPitch,
          shinRestPitch: shinRestPitch,
          uaRestOut: uaRestOut,
          uaRestPitch: uaRestPitch,
          faRestPitch: faRestPitch,
          faRestOut: faRestOut,
          bakedElbowBend: clamp(faRestPitch - uaRestPitch, 0, 0.45)
        };
      }
      const scale = g.userData.body && isFinite(g.userData.body.scale.x) && g.userData.body.scale.x > 0.2
        ? g.userData.body.scale.x : 1.0;
      const sideL = measureSide("l");
      const sideR = measureSide("r");
      // Contrapposto bind poses slightly unload one boot (+3..8 mm); use the grounded boot's ankle height for both feet.
      const groundFootY = Math.min(sideL.footRestY, sideR.footRestY);
      sideL.footRestY = groundFootY;
      sideR.footRestY = groundFootY;
      return { l: sideL, r: sideR, bodyScale: scale };
    }
    // Exact stance-locked sagittal foot trajectory for cycle u in [0, 1):
    // 0.00..0.08 heel rocker -> 0.08..0.38 zero-slip flat stance -> 0.38..0.59 ball push-off rocker -> 0.59..1.00 swing arch.
    function sampleFootTrajectory(uIn, strideLen, footLen, heelLen, footRestY, amp) {
      const u = ((uIn % 1) + 1) % 1;
      const a = clamp(amp, 0, 1);
      const sl = strideLen * a;
      const zStrike = 0.285 * (sl / STRIDE_LEN);
      const heelAngle0 = -0.22 * a; // -12.6 deg crisp dorsiflexed heel contact
      const pushAngle1 = 0.66 * a;  // +37.8 deg natural plantarflexed push-off onto ball of foot

      const zFlatAt = function (uu) { return zStrike - uu * sl; };
      const zStrikeActual = (zFlatAt(0) - heelLen) + heelLen * Math.cos(heelAngle0);
      const yStrikeActual = footRestY + heelLen * Math.sin(-heelAngle0);
      const zBallOff = zFlatAt(STANCE_FRAC) + footLen;
      const zOffActual = zBallOff - footLen * Math.cos(pushAngle1);
      const yOffActual = footRestY + footLen * Math.sin(pushAngle1);

      if (u < HEEL_END) {
        const t = smoothStep(0, HEEL_END, u);
        const pitch = heelAngle0 * (1 - t);
        const zHeel = zFlatAt(u) - heelLen;
        return {
          z: zHeel + heelLen * Math.cos(pitch),
          y: footRestY + heelLen * Math.sin(-pitch),
          pitch: pitch,
          toe: 0,
          stance: true
        };
      }
      if (u < PUSH_START) {
        return { z: zFlatAt(u), y: footRestY, pitch: 0, toe: 0, stance: true };
      }
      if (u < STANCE_FRAC) {
        const t = (u - PUSH_START) / (STANCE_FRAC - PUSH_START);
        const s = t * t; // quadratic onset: heel stays low in terminal stance, crisp push-off in pre-swing
        const pitch = pushAngle1 * s;
        const zBall = zFlatAt(u) + footLen;
        return {
          z: zBall - footLen * Math.cos(pitch),
          y: footRestY + footLen * Math.sin(pitch),
          pitch: pitch,
          toe: -pitch * 0.85,
          stance: true
        };
      }
      const w = (u - STANCE_FRAC) / (1 - STANCE_FRAC);
      const swingDur = 1 - STANCE_FRAC;
      const vOffW = 0.05 * a * swingDur;
      const vStrikeW = (-sl * 0.45) * swingDur;
      const z = hermite(zOffActual, vOffW, zStrikeActual, vStrikeW, w);
      const yBase = yOffActual * (1 - smoothStep(0, 1, w)) + yStrikeActual * smoothStep(0, 1, w);
      const y = yBase + 0.042 * a * Math.sin(Math.pow(w, 0.85) * Math.PI);
      // Continuous swing-phase ankle roll: retains toe-down plantarflexion through early swing,
      // sweeps smoothly through neutral near mid-swing (zero flat horizontal float), and dorsiflexes
      // crisply into heel-strike preparation before contact.
      const rollT = clamp(w / 0.90, 0, 1);
      const pitch = hermite(pushAngle1, -0.35 * a, heelAngle0, -0.28 * a, rollT);
      const toe = -pushAngle1 * 0.85 * (1 - smoothStep(0, 0.28, w));
      return { z: z, y: y, pitch: pitch, toe: toe, stance: false };
    }
    // Exact 2-bone analytic sagittal leg IK: guarantees zero knee hyperextension & exact foot-ground placement.
    function solveLegIK(L1, L2, dz, dy) {
      const maxReach = (L1 + L2) * 0.9985; // enforces >= ~6 deg soft anatomical knee bend (never hyperextended)
      const minReach = Math.abs(L1 - L2) + 0.05;
      const d = clamp(Math.hypot(dz, dy), minReach, maxReach);
      const phi = Math.atan2(-dz, -dy);
      const cosA = clamp((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d), -1, 1);
      const cosB = clamp((L1 * L1 + L2 * L2 - d * d) / (2 * L1 * L2), -1, 1);
      const alpha = Math.acos(cosA);
      const kneeFlex = Math.PI - Math.acos(cosB);
      return { thighPitch: phi - alpha, kneeFlex: kneeFlex };
    }
    // Full anatomical walking pose at cycle phase (0 = left heel-strike, pi/2 = left mid-stance, pi = right heel-strike).
    // calib: optional per-side bind-pose calibration from calibrateSkeleton(). opts: { holdLeft, holdRight, style, turnRate }.
    function computeWalkPose(phase, amp, speedRatio, calib, opts) {
      const ph = isFinite(phase) ? phase : 0;
      const a = clamp(amp, 0, 1);
      const sr = clamp(speedRatio === undefined ? 1 : speedRatio, 0, 1.5);
      const cal = calib || DEFAULT_CALIB;
      const cL = cal.l || DEFAULT_SIDE_CALIB;
      const cR = cal.r || DEFAULT_SIDE_CALIB;
      const o = opts || {};
      const style = o.style || {};
      const strideScale = clamp(style.strideScale || 1.0, 0.90, 1.08);
      const armScale = clamp(style.armScale || 1.0, 0.82, 1.16);
      const leanBias = clamp(style.leanBias || 0.0, -0.015, 0.025);
      const turnBank = clamp((o.turnRate || 0) * 0.022, -0.045, 0.045) * a;
      const effStride = STRIDE_LEN * strideScale;

      const uL = ((ph / (Math.PI * 2)) % 1 + 1) % 1;
      const uR = (uL + 0.5) % 1;
      const cph = Math.cos(ph);
      const sph = Math.sin(ph);

      // Single-frequency lateral weight shift over stance leg (+X left at ph = pi/2, -X right at ph = 3*pi/2).
      const pelvisShiftX = Math.sin(ph - 0.12) * 0.021 * a;
      // Axial counter-rotation: left leg forward (cph > 0) rotates left hip forward (-Y), chest counter-rotates (+Y).
      const pelvisYaw = -cph * 0.068 * a;
      // Gentle Trendelenburg hip drop over single-support stance leg.
      const pelvisRoll = Math.sin(ph - 0.10) * 0.028 * a;
      const trunkLean = (0.026 + 0.020 * sr + leanBias) * a;

      const fL = sampleFootTrajectory(uL, effStride, cL.footLen, cL.heelLen, cL.footRestY, a);
      const fR = sampleFootTrajectory(uR, effStride, cR.footLen, cR.heelLen, cR.footRestY, a);

      // Smooth C-infinity double-frequency inverted-pendulum pelvis height, capped dynamically by stance reach
      // so neither planted boot ever sinks into concrete or hovers in mid-air on any worker archetype.
      const avgHipRestY = 0.5 * (cL.hipRestY + cR.hipRestY);
      const avgFootRestY = 0.5 * (cL.footRestY + cR.footRestY);
      const avgLegSum = 0.5 * ((cL.L1 + cL.L2) + (cR.L1 + cR.L2));
      const crestHipY = avgFootRestY + avgLegSum * 0.9978;
      const nomHipY = avgHipRestY + ((crestHipY - avgHipRestY) - 0.0175 * (1 + Math.cos(2 * ph - 0.20))) * a;

      let hipY = nomHipY;
      const sidesForCap = [
        { f: fL, c: cL, sgn: 1 },
        { f: fR, c: cR, sgn: -1 }
      ];
      for (let i = 0; i < 2; i++) {
        const sc = sidesForCap[i];
        if (!sc.f.stance) continue;
        const maxR = (sc.c.L1 + sc.c.L2) * 0.9985;
        const dHipZ = -sc.sgn * sc.c.hipHalfX * Math.sin(pelvisYaw);
        const dHipY = sc.sgn * sc.c.hipHalfX * Math.sin(pelvisRoll);
        const horiz = sc.f.z - dHipZ;
        const vertMax = Math.sqrt(Math.max(0.01, maxR * maxR - horiz * horiz));
        // Convert per-side hip socket ceiling back to center-of-pelvis height.
        const cap = sc.f.y + vertMax - 0.0012 - dHipY - (sc.c.hipRestY - avgHipRestY);
        if (cap < hipY) hipY = cap;
      }
      const pelvisBobY = (hipY - avgHipRestY) * a;

      function sidePose(sd, f, c) {
        const sgn = sd === "l" ? 1 : -1;
        const p = sd === "l" ? ph : ph + Math.PI;
        // Slight inertial lag on arm swing makes upper body feel naturally weighted, not bolted to legs.
        const pArm = p - 0.16;
        const cpArm = Math.cos(pArm);
        const sp = Math.sin(p);

        // Account for hip socket displacement from pelvis yaw & roll so stance boot stays dead-locked on floor.
        const dHipZ = -sgn * c.hipHalfX * Math.sin(pelvisYaw);
        const dHipY = sgn * c.hipHalfX * Math.sin(pelvisRoll);
        const socketY = c.hipRestY + pelvisBobY + dHipY;
        const dz = f.z - dHipZ;
        const dy = f.y - socketY;
        const ik = solveLegIK(c.L1, c.L2, dz, dy);

        // Subtract character's exact baked bind-pose thigh & shin pitches so anatomical angles match 1:1.
        const hipX = ik.thighPitch - c.thighRestPitch;
        // Counter-yaw thigh against pelvis yaw so planted boot tracks straight forward (+subtle 2 deg toe-out).
        const hipYRot = -pelvisYaw * 0.88 + sgn * 0.032 * a;
        // Counter-adduct against pelvis roll so stance leg stays plumb under body weight.
        const hipZ = -pelvisRoll * 0.85 + sgn * (0.010 - sp * 0.008 * a);
        const kneeX = ik.kneeFlex + (c.thighRestPitch - c.shinRestPitch);
        const shinWorldPitch = ik.thighPitch + ik.kneeFlex;
        const footX = f.pitch - (shinWorldPitch - c.shinRestPitch);
        const toeX = f.toe;

        // Upper body arms: compensate baked outward abduction (8..13 deg) & baked forearm bend (6..16 deg)
        // so arms hang naturally close to the ribs/hips with balanced forward/back pendulum swing.
        const holding = (sd === "l" && o.holdLeft) || (sd === "r" && o.holdRight);
        let armX, armY, armZ, elbowX, elbowY, elbowZ, wristX, wristY, wristZ, clavY, clavZ;
        if (holding) {
          // Carrying clipboard (left, tucked snugly against ribcage/forearm with side-rail grip, zero waiter-tray hold)
          // or coffee cup (right).
          const bounce = Math.sin(2 * ph - 0.3) * 0.015 * a;
          const wantArmOut = sd === "l" ? 0.055 : 0.075;
          armX = -((sd === "l" ? 0.14 : 0.18) + bounce - c.uaRestPitch);
          armY = -sgn * (sd === "l" ? 0.06 : 0.06);
          armZ = sgn * (wantArmOut - c.uaRestOut);
          elbowX = -Math.max(0.32, (sd === "l" ? 1.02 : 0.78) - c.bakedElbowBend + bounce * 1.2);
          elbowY = -sgn * (sd === "l" ? 0.34 : 0.32);
          elbowZ = -sgn * clamp(c.faRestOut * 0.4, 0, 0.03);
          wristX = sd === "l" ? 0.04 : 0.04;
          wristY = sd === "l" ? 0.36 : -0.06;
          wristZ = sd === "l" ? -0.04 : 0.03;
          clavY = -sgn * 0.02 * a;
          clavZ = -sgn * 0.015;
        } else {
          // Symmetric relaxed human arm swing: ~15 deg back (-0.25 rad) to ~17 deg forward (+0.29 rad).
          const fwdBias = 0.02;
          const armFwdPitch = (-cpArm * 0.27 * armScale + fwdBias) * a;
          const fwdSwing = Math.max(0, -cpArm);
          // Natural carry angle (~7.2 deg outward from vertical), clearing thighs cleanly without zombie splay.
          const hipPassClear = (1 - Math.abs(cpArm)) * 0.018 * a;
          const wantArmOut = 0.125 + hipPassClear;
          armX = -(armFwdPitch - c.uaRestPitch);
          armY = -sgn * (0.018 + 0.030 * fwdSwing) * a;
          armZ = sgn * (wantArmOut - c.uaRestOut);
          // Anatomical elbow flexion: soft 14 deg (0.24 rad) on backswing to 33 deg (0.58 rad) on forward swing.
          const wantElbowFlex = (0.24 + 0.34 * fwdSwing * armScale) * a + 0.16 * (1 - a);
          elbowX = -Math.max(0.02, wantElbowFlex - c.bakedElbowBend);
          elbowY = -sgn * (0.025 + 0.040 * fwdSwing) * a;
          elbowZ = -sgn * clamp(c.faRestOut * 0.45, 0, 0.04);
          wristX = 0.02 * fwdSwing * a;
          wristY = 0;
          wristZ = -sgn * 0.02;
          clavY = sgn * cpArm * 0.038 * a;
          clavZ = -sgn * 0.016;
        }
        return {
          upperleg: [hipX, hipYRot, hipZ],
          lowerleg: [kneeX, 0, 0],
          foot: [footX, 0, 0],
          toe: [toeX, 0, 0],
          clavicle: [0, clavY, clavZ],
          upperarm: [armX, armY, armZ],
          lowerarm: [elbowX, elbowY, elbowZ],
          wrist: [wristX, wristY, wristZ],
          anatomicalKnee: ik.kneeFlex,
          anatomicalThigh: ik.thighPitch,
          footTargetZ: f.z,
          footTargetY: f.y
        };
      }

      return {
        pelvisBobY: pelvisBobY,
        pelvisShiftX: pelvisShiftX,
        hips: [0, pelvisYaw, pelvisRoll],
        spine03: [trunkLean, cph * 0.028 * a, -pelvisRoll * 0.85 + turnBank],
        spine02: [0.012 * a, cph * 0.042 * a, -pelvisRoll * 0.15 + turnBank * 0.5],
        spine01: [0, cph * 0.046 * a, 0],
        neckCounterYaw: -cph * 0.046 * a,
        l: sidePose("l", fL, cL),
        r: sidePose("r", fR, cR)
      };
    }
    // Aperiodic human weight-shifting sway (shifts feet every 6-11 s with natural dwells, not a uniform sine wave).
    function computeWeightShift(t, seed) {
      const sd = isFinite(seed) ? seed : 1.0;
      const period = 6.2 + ((sd * 1.73) % 4.6); // 6.2..10.8 s per dwell-shift segment
      const u = (Math.max(0, t) + sd * 3.1) / period;
      const seg = Math.floor(u);
      const frac = u - seg;
      function targetAt(n) {
        const v = Math.sin(n * 12.9898 + sd * 78.233) * 43758.5453;
        const r = v - Math.floor(v);
        if (r < 0.36) return -1.0;
        if (r > 0.64) return 1.0;
        return (r - 0.5) * 2.2;
      }
      const prev = targetAt(seg);
      const next = targetAt(seg + 1);
      // Hold stance for ~76% of the segment, then shift weight smoothly over the final ~24%.
      const k = smoothStep(0.76, 1.0, frac);
      const micro = Math.sin(t * (0.41 + (sd % 0.13)) + sd * 2.1) * 0.08;
      return clamp(prev + (next - prev) * k + micro, -1.1, 1.1);
    }
    // Per-character breathing cycle at 0.21-0.28 Hz with natural faster-inhale / slower-exhale profile.
    function computeBreathing(t, seed) {
      const sd = isFinite(seed) ? seed : 1.0;
      const hz = 0.21 + ((sd * 0.37) % 0.07); // 0.21..0.28 Hz
      const ph = (t * hz * Math.PI * 2) + sd * 2.3;
      const raw = 0.5 + 0.5 * Math.sin(ph);
      return Math.pow(raw, 1.35) - 0.42; // [-0.42..+0.58]
    }
    // Splits gaze naturally across upper torso, neck, and head with anatomical clamps.
    function computeGazeChain(targetYaw, targetPitch) {
      const y = clamp(targetYaw, -0.95, 0.95);
      const p = clamp(targetPitch, -0.44, 0.44);
      return {
        spineYaw: y * 0.18,
        neckYaw: y * 0.38,
        headYaw: y * 0.44,
        neckPitch: p * 0.36,
        headPitch: p * 0.64
      };
    }
    // Expressive per-character speaking gesture offsets (MPFB2 local axes, YXZ arms).
    function computeSpeakerGesture(who, t, seed, talkBlend, opts) {
      const tb = clamp(talkBlend, 0, 1);
      const sd = isFinite(seed) ? seed : 1.0;
      const seated = !!(opts && opts.seated);
      const pushK = clamp((opts && opts.pushK) || 0, 0, 1);
      // Compound organic speech cadence (avoids metronomic single sine).
      const c1 = Math.sin(t * 4.3 + sd);
      const c2 = Math.sin(t * 7.1 + sd * 2.4);
      const c3 = Math.sin(t * 2.1 + sd * 0.7);
      const beat = clamp(0.55 * c1 + 0.30 * c2 + 0.15 * c3, -1, 1);
      const wave = 0.5 + 0.5 * beat;
      const jaw = Math.max(0, 0.022 + 0.032 * wave + 0.018 * Math.max(0, c2)) * tb;
      const out = {
        spineX: 0, spineY: 0, headPitch: 0, headYaw: 0, jaw: jaw,
        clavL: [0, 0, 0], clavR: [0, 0, 0],
        armL: null, elbL: null, wristL: null,
        armR: null, elbR: null, wristR: null
      };
      if (tb <= 0.005 && pushK <= 0.005) return out;

      if (who === "stan") {
        // Joking conversational gesture: dominant right forearm lifts to chest height with tucked elbow
        // and natural open wrist while left arm stays casually grounded near his side (no symmetric zombie splay).
        const open = 0.5 + 0.5 * Math.sin(t * 2.8 + sd);
        out.spineX = (0.030 + 0.018 * open) * tb;
        out.spineY = c3 * 0.055 * tb;
        out.headPitch = (0.045 * c1 + 0.02) * tb;
        out.headYaw = c3 * 0.075 * tb;
        out.armL = [-0.05 - 0.03 * open, -0.02, -0.025];
        out.elbL = [-0.22 - 0.08 * wave, -0.12, 0.01];
        out.wristL = [0.02, -0.04, -0.02];
        out.armR = [-0.22 - 0.10 * wave, 0.06, 0.04];
        out.elbR = [-1.18 - 0.18 * open, 0.30 - 0.10 * open, -0.02];
        out.wristR = [0.10 + 0.06 * open, -0.20 - 0.10 * open, 0.04];
      } else if (who === "devon") {
        // Eager younger worker: seated left hand rests cleanly on top of left thigh while right forearm lifts
        // toward chest level with relaxed wrist; standing uses the same asymmetric right-led gesture.
        const q = Math.sin(t * 5.2 + sd);
        const q2 = 0.5 + 0.5 * q;
        out.spineX = (seated ? 0.055 : 0.035) * tb;
        out.spineY = c3 * 0.045 * tb;
        out.headPitch = (0.055 * c1 - (seated ? 0.04 : 0)) * tb;
        out.armR = [seated ? -0.34 - 0.08 * q2 : -0.22 - 0.10 * q2, 0.06, 0.025];
        out.elbR = [seated ? -1.04 - 0.16 * q2 : -0.98 - 0.18 * q2, 0.28 - 0.08 * q2, -0.02];
        out.wristR = [0.08 + 0.04 * q2, -0.16 - 0.08 * q2, 0.03];
        out.armL = [seated ? -0.30 - 0.04 * wave : -0.05 - 0.04 * wave, -0.05, seated ? 0.02 : -0.02];
        out.elbL = [seated ? -0.78 - 0.08 * wave : -0.24 - 0.08 * wave, seated ? -0.24 : -0.10, 0.02];
        out.wristL = [seated ? 0.06 : 0.02, seated ? 0.04 : -0.02, -0.02];
      } else if (who === "marek") {
        // Understated, dry veteran: left arm stays relaxed close to hip, right elbow stays tucked while forearm
        // lifts cleanly to lower-chest height for an economical dismissive beat.
        const lift = 0.5 + 0.5 * Math.sin(t * 2.2 + sd);
        out.spineX = 0.02 * tb;
        out.headPitch = (0.04 + 0.03 * c3) * tb;
        out.headYaw = Math.sin(t * 3.1 + sd) * 0.11 * tb;
        out.armR = [-0.18 - 0.08 * lift, 0.05, 0.045];
        out.elbR = [-0.94 - 0.18 * wave, 0.28 - 0.08 * lift, -0.02];
        out.wristR = [0.06 + 0.04 * lift, -0.14 - 0.06 * lift, 0.03];
      } else if (who === "hector") {
        // Worried, anxious gesture: left hand stays tucked close at belt level while right forearm rises toward
        // mid-chest in an inward pleading beat, keeping both shoulders & elbows naturally forward with zero twist.
        const rub = Math.sin(t * 4.2 + sd);
        const plead = 0.5 + 0.5 * Math.sin(t * 3.1 + sd);
        out.spineX = 0.040 * tb;
        out.headPitch = (0.06 + 0.04 * c1) * tb;
        out.clavL = [0, -0.025 * tb, 0.024 * tb];
        out.clavR = [0, 0.025 * tb, -0.024 * tb];
        out.armL = [-0.14 - 0.03 * plead, -0.04, -0.04];
        out.elbL = [-0.62 - 0.08 * plead, -0.74 - 0.04 * rub, 0.02];
        out.wristL = [0.03, -0.04, -0.02];
        out.armR = [-0.24 - 0.06 * plead, 0.06, 0.04];
        out.elbR = [-0.96 - 0.14 * wave, 0.56 - 0.08 * plead, -0.02];
        out.wristR = [0.08 + 0.04 * plead, -0.14, 0.03];
      } else if (who === "glen") {
        // Measured asymmetric standing executive speaking gestures on plant_manager_m (natural standing rest):
        // Left arm stays calm and grounded near his hip/side; dominant right forearm lifts cleanly to lower-chest
        // height with dignified open emphasis and neutral wrists so fingers and tailored cuffs stay 100% natural.
        const sweep = Math.sin(t * 0.72 + 0.4);
        const emphR = 0.5 + 0.5 * Math.sin(t * 2.1 + sd);
        const emphL = 0.5 + 0.5 * Math.sin(t * 1.35 + sd + 1.8);
        out.spineX = (0.018 + 0.012 * emphR) * tb;
        out.spineY = sweep * 0.080 * tb;
        out.headPitch = (0.032 * c1 + 0.010) * tb;
        out.headYaw = sweep * 0.16 * tb;
        out.armL = [-0.04 - 0.03 * emphL, -0.02, -0.02];
        out.elbL = [-0.24 - 0.08 * emphL, -0.08, 0.01];
        out.wristL = [0.0, 0.0, 0.0];
        out.armR = [-0.22 - 0.09 * wave, 0.08 + 0.04 * emphR, 0.03];
        out.elbR = [-0.88 - 0.18 * emphR, 0.24 - 0.08 * emphR, -0.02];
        out.wristR = [0.04, -0.10 - 0.06 * emphR, 0.02];
      } else if (who === "dale") {
        // Uncomfortable supervisor: slight apologetic shoulder lift, understated low right-hand beat well clear of clipboard.
        const g1 = 0.5 + 0.5 * Math.sin(t * 2.5 + sd);
        out.spineX = 0.040 * tb;
        out.headPitch = (0.04 + 0.035 * c1) * tb;
        out.clavL = [0, 0, 0.035 * tb];
        out.clavR = [0, 0, -0.035 * tb];
        out.armR = [-0.06 - 0.07 * g1, 0.04, 0.04];
        out.elbR = [-0.42 - 0.14 * wave, 0.18 - 0.06 * g1, -0.02];
        out.wristR = [0.02 * g1, -0.02 + 0.03 * c1, 0.02];
      } else if (who === "linda") {
        // Composed seated HR posture (investor_exec_f): steady direct eye contact onto Roger when speaking,
        // left hand elevated gently OVER her right wrist/dorsum with zero finger-through-knuckle clipping;
        // right hand rests poised low on the blotter and reaches low forward to slide the severance envelope.
        const g1 = 0.5 + 0.5 * Math.sin(t * 2.4 + sd);
        const g2 = Math.sin(t * 1.7 + 1.2);
        out.spineX = 0.018 * tb + 0.12 * pushK;
        out.spineY = g2 * 0.020 * tb - 0.06 * pushK;
        out.headPitch = (-0.04 + 0.024 * c1) * tb + 0.14 * pushK;
        out.armR = [0.02 - 0.03 * tb - 0.20 * pushK, 0.02 - 0.03 * tb - 0.14 * pushK, -0.02 - 0.02 * tb - 0.02 * pushK];
        out.elbR = [0.02 - 0.04 * tb * g1 + 0.28 * pushK, 0.05 - 0.07 * tb - 0.22 * pushK, 0.015 * tb * g2];
        out.wristR = [-0.12 - 0.02 * tb * g1 - 0.06 * pushK, 0.05 - 0.03 * tb, -0.05];
        out.armL = [-0.09 - 0.01 * tb, -0.06, 0.05];
        out.elbL = [-0.07 - 0.02 * tb * (1 - g1 * 0.3), -0.10 + 0.02 * tb, 0.02 - 0.01 * tb * g2];
        out.wristL = [-0.10, -0.08, 0.04];
      }
      return out;
    }
    // 4-stage press-tending loop synced to press ram phase [0..1):
    // 0.00-0.28 reach twin palm buttons -> 0.28-0.46 lean back & watch stamp -> 0.46-0.74 retrieve & inspect -> 0.74-1.00 turn & drop into side tub.
    function computePressCycle(u, tubSide) {
      const cy = ((u % 1) + 1) % 1;
      const side = tubSide < 0 ? -1 : 1;
      const palmK = smoothStep(0.02, 0.09, cy) * (1 - smoothStep(0.24, 0.31, cy));
      const watchK = smoothStep(0.27, 0.34, cy) * (1 - smoothStep(0.44, 0.50, cy));
      const reachInK = smoothStep(0.47, 0.55, cy) * (1 - smoothStep(0.62, 0.69, cy));
      const inspectK = smoothStep(0.58, 0.64, cy) * (1 - smoothStep(0.75, 0.81, cy));
      const turnK = smoothStep(0.74, 0.84, cy) * (1 - smoothStep(0.93, 0.99, cy));
      const dropK = smoothStep(0.83, 0.88, cy) * (1 - smoothStep(0.91, 0.96, cy));
      const hasBracket = cy >= 0.54 && cy <= 0.89;
      return {
        bodyYawDelta: side * 0.96 * turnK,
        spineX: 0.03 + 0.16 * palmK - 0.05 * watchK + 0.05 * reachInK + 0.02 * inspectK + 0.08 * dropK,
        spineY: side * 0.24 * turnK,
        kneeX: 0.04 + 0.06 * palmK + 0.05 * reachInK + 0.07 * dropK,
        armL: [
          -0.14 - 0.96 * palmK - 0.14 * watchK - 0.14 * inspectK - 0.12 * turnK,
          -0.16 * palmK - 0.12 * inspectK,
          0.06 - 0.04 * palmK
        ],
        elbL: [
          -0.22 - 0.10 * palmK - 0.34 * watchK - 0.44 * inspectK - 0.20 * turnK,
          -0.06 * palmK - 0.24 * inspectK,
          0.04
        ],
        armR: [
          -0.14 - 0.94 * palmK - 0.14 * watchK - 0.66 * reachInK - 0.54 * inspectK - 0.42 * turnK - 0.18 * dropK,
          0.12 * palmK + 0.18 * reachInK + 0.22 * inspectK - 0.12 * turnK,
          -0.06 + 0.02 * palmK - 0.06 * reachInK
        ],
        elbR: [
          -0.22 - 0.08 * palmK - 0.34 * watchK - 1.06 * reachInK - 1.18 * inspectK - 0.84 * turnK + 0.18 * dropK,
          0.06 * palmK + 0.28 * reachInK + 0.34 * inspectK + 0.10 * turnK,
          -0.04
        ],
        wristL: [0.38 * palmK, -0.34 * palmK, 0],
        wristR: [0.38 * palmK, 0.34 * palmK, 0],
        headPitch: 0.18 * palmK - 0.08 * watchK + 0.12 * reachInK + 0.20 * inspectK + 0.18 * dropK,
        headYaw: side * 0.24 * turnK,
        hasBracket: hasBracket
      };
    }
    // Realistic 7.4 s smoking cycle: relaxed hip-shifted idle -> raise cig to lips + head tilt -> drag -> lower -> cold-air exhale.
    function computeSmokerCycle(t, phaseOffset) {
      const cy = ((t + (phaseOffset || 0)) % 7.4 + 7.4) % 7.4;
      const raise = smoothStep(2.6, 3.65, cy) * (1 - smoothStep(4.75, 5.65, cy));
      const dragGlow = smoothStep(3.55, 4.10, cy) * (1 - smoothStep(4.65, 5.15, cy));
      const exhale = smoothStep(5.35, 5.95, cy) * (1 - smoothStep(6.55, 7.25, cy));
      const breathPuff = (cy > 1.15 && cy < 1.85);
      return {
        raise: raise,
        dragGlow: dragGlow,
        exhale: exhale,
        exhaling: cy > 5.45 && cy < 6.85,
        coldBreath: breathPuff,
        hipsZ: 0.038 + Math.sin(t * 0.45) * 0.012,
        spineZ: -0.034 - Math.sin(t * 0.45) * 0.010,
        spineX: 0.032 - exhale * 0.024,
        clavL: [0, 0, -0.032],
        clavR: [0, 0, 0.026 - raise * 0.055],
        armR: [-0.28 - raise * 0.76, 0.08 + raise * 0.16, -0.06 + raise * 0.10],
        elbR: [-0.82 - raise * 0.56, 0.24 + raise * 0.30, -0.04 + raise * 0.06],
        wristR: [-0.12 + raise * 0.02, -0.58 - raise * 0.42, 0.14 + raise * 0.04],
        // Relaxed left arm resting casually near hip/pocket with natural outward elbow clearance.
        armL: [0.04, -0.05, 0.12],
        elbL: [-0.34, -0.28, -0.06],
        headPitch: raise * 0.10 - exhale * 0.17,
        headYaw: -raise * 0.08 + exhale * 0.07
      };
    }

    // Exact 2D signed-outside distance from (x, z) to an axis-aligned rectangle [minX, minZ, maxX, maxZ] (0 inside).
    function rectOutsideDist(x, z, rect) {
      if (!rect) return Infinity;
      const dx = Math.max(rect[0] - x, 0, x - rect[2]);
      const dz = Math.max(rect[1] - z, 0, z - rect[3]);
      return Math.hypot(dx, dz);
    }

    // Pure collision-clearance solver for the hauled pallet jack & carried 0.90 x 1.20 m parts box.
    // Prevents the carried box from clipping diagonally through static bins (e.g. plant_floor_full_tubs) or racks
    // when turning or steering around Press 4 and Staging.
    function resolvePalletJackPose(playerPose, curJack, carryingBox, clearanceFn) {
      const baseLead = carryingBox ? 0.90 : 0.96;
      const pYaw = playerPose.yaw || 0;
      const fx0 = -Math.sin(pYaw), fz0 = -Math.cos(pYaw);
      const wantX = playerPose.x + fx0 * baseLead;
      const wantZ = playerPose.z + fz0 * baseLead;
      if (typeof clearanceFn !== "function") {
        return { x: wantX, z: wantZ, yaw: pYaw, adjusted: false };
      }
      const minClear = carryingBox ? 0.14 : 0.10;
      // 9 sample points covering the carried 0.90 x 1.20 m parts box footprint (center, 4 corners, 4 edge mids)
      // plus the jack chassis pump block, or fork tips when empty.
      const boxSamples = carryingBox
        ? [
            [0, -0.86], [-0.46, -0.26], [0.46, -0.26], [-0.46, -1.46], [0.46, -1.46],
            [0, -0.26], [0, -1.46], [-0.46, -0.86], [0.46, -0.86],
            [0, 0.02]
          ]
        : [[0, -0.78], [-0.26, -1.35], [0.26, -1.35], [0, 0.02]];

      function worstClearance(jx, jz, jyaw) {
        const fx = -Math.sin(jyaw), fz = -Math.cos(jyaw);
        const rx = Math.cos(jyaw), rz = -Math.sin(jyaw);
        let mn = Infinity;
        for (let i = 0; i < boxSamples.length; i++) {
          const sx = jx + rx * boxSamples[i][0] - fx * boxSamples[i][1];
          const sz = jz + rz * boxSamples[i][0] - fz * boxSamples[i][1];
          const c = clearanceFn(sx, sz);
          if (c < mn) mn = c;
        }
        return mn;
      }

      if (worstClearance(wantX, wantZ, pYaw) >= minClear) {
        return { x: wantX, z: wantZ, yaw: pYaw, adjusted: false };
      }

      // Search nearby steering yaw deflections & lead pull-ins to glide cleanly around adjacent bins without clipping.
      const yawOffsets = [0, 0.18, -0.18, 0.36, -0.36, 0.56, -0.56, 0.78, -0.78, 1.05, -1.05, 1.35, -1.35, 1.65, -1.65];
      const leadSteps = [baseLead, baseLead - 0.14, baseLead - 0.28, baseLead + 0.14];
      const latSteps = [0, 0.22, -0.22, 0.44, -0.44];
      const rightX = Math.cos(pYaw), rightZ = -Math.sin(pYaw);
      let best = null;
      let bestScore = Infinity;

      for (let li = 0; li < leadSteps.length; li++) {
        const ld = leadSteps[li];
        for (let si = 0; si < latSteps.length; si++) {
          const lat = latSteps[si];
          const cx = playerPose.x + fx0 * ld + rightX * lat;
          const cz = playerPose.z + fz0 * ld + rightZ * lat;
          if (clearanceFn(cx, cz) < 0.12) continue;
          for (let yi = 0; yi < yawOffsets.length; yi++) {
            const dy = yawOffsets[yi];
            const cy = wrapAngle(pYaw + dy);
            const cl = worstClearance(cx, cz, cy);
            if (cl < minClear) continue;
            const score = Math.abs(dy) * 1.4 + Math.abs(ld - baseLead) * 1.8 + Math.abs(lat) * 2.2
              + (curJack ? Math.abs(wrapAngle(cy - curJack.yaw)) * 0.25 : 0);
            if (score < bestScore) {
              bestScore = score;
              best = { x: cx, z: cz, yaw: cy, adjusted: true };
            }
          }
        }
      }
      if (best) return best;
      if (curJack && worstClearance(curJack.x, curJack.z, curJack.yaw) >= minClear * 0.6) {
        return { x: curJack.x, z: curJack.z, yaw: curJack.yaw, adjusted: true };
      }
      return { x: wantX, z: wantZ, yaw: pYaw, adjusted: true };
    }

    // Computes binocular eye yaw/pitch in eye-parent local space so left and right eyes converge symmetrically on a close target.
    // When symmetricLock is enabled, both eyes share identical cyclopean pitch and symmetric yaw from the inter-ocular midpoint
    // so baked head tilt/yaw offsets or tight close-up camera angles can never introduce unilateral eye drift.
    function computeEyeVergence(targetLocal, eyeLeftPos, eyeRightPos, opts) {
      const o = opts || {};
      const yawBias = isFinite(o.yawBias) ? o.yawBias : 0;
      const convergeBias = isFinite(o.convergeBias) ? o.convergeBias : 0;
      const pitchBias = isFinite(o.pitchBias) ? o.pitchBias : 0;
      const maxYaw = isFinite(o.maxYaw) ? o.maxYaw : 0.32;
      const maxPitch = isFinite(o.maxPitch) ? o.maxPitch : 0.22;
      const epL = eyeLeftPos || [0.03, 0.09, 0.10];
      const epR = eyeRightPos || [-0.03, 0.09, 0.10];
      if (o.symmetricLock) {
        const mx = ((epL[0] || 0) + (epR[0] || 0)) * 0.5;
        const my = ((epL[1] || 0) + (epR[1] || 0)) * 0.5;
        const mz = ((epL[2] || 0) + (epR[2] || 0)) * 0.5;
        const dx = (targetLocal[0] || 0) - mx;
        const dy = (targetLocal[1] || 0) - my;
        const dz = (targetLocal[2] || 0) - mz;
        if (dz <= 0.06 || !isFinite(dx) || !isFinite(dy) || !isFinite(dz)) return { l: [0, 0], r: [0, 0] };
        const baseYaw = clamp(Math.atan2(dx, dz) + yawBias, -maxYaw, maxYaw);
        const pitch = clamp(-Math.atan2(dy, Math.hypot(dx, dz)) + pitchBias, -maxPitch, maxPitch);
        const yawL = clamp(baseYaw - convergeBias, -maxYaw, maxYaw);
        const yawR = clamp(baseYaw + convergeBias, -maxYaw, maxYaw);
        return { l: [pitch, yawL], r: [pitch, yawR] };
      }
      function aim(ep, sideSign) {
        const dx = (targetLocal[0] || 0) - (ep[0] || 0);
        const dy = (targetLocal[1] || 0) - (ep[1] || 0);
        const dz = (targetLocal[2] || 0) - (ep[2] || 0);
        if (dz <= 0.06 || !isFinite(dx) || !isFinite(dy) || !isFinite(dz)) return [0, 0];
        // Left eye (+X) converges inward with -Y yaw; right eye (-X) converges inward with +Y yaw.
        const yaw = clamp(Math.atan2(dx, dz) + yawBias + sideSign * convergeBias, -maxYaw, maxYaw);
        const pitch = clamp(-Math.atan2(dy, Math.hypot(dx, dz)) + pitchBias, -maxPitch, maxPitch);
        return [pitch, yaw];
      }
      const l = aim(epL, -1);
      const r = aim(epR, 1);
      return { l: l, r: r };
    }

    // Strict interior bounds of the plant_entrance cafeteria / break room in plant-local coords (x in [-8.0, -1.0],
    // z in [-11.0, -4.2], with a 0.25 m margin past the corridor wall/door jamb at x = -1.0 so corridor players
    // outside the cafeteria can never trigger interior break-room interactions like the coffee pot).
    function isInsideBreakRoomLocal(lx, lz) {
      return isFinite(lx) && isFinite(lz) && lx >= -8.0 && lx <= -1.25 && lz >= -11.0 && lz <= -4.25;
    }

    return Object.freeze({
      STRIDE_LEN: STRIDE_LEN,
      STANCE_FRAC: STANCE_FRAC,
      MAX_TURN_RATE: MAX_TURN_RATE,
      ACCEL_SEC: ACCEL_SEC,
      DECEL_SEC: DECEL_SEC,
      DEFAULT_CALIB: DEFAULT_CALIB,
      clamp: clamp,
      wrapAngle: wrapAngle,
      smoothStep: smoothStep,
      hashSeed: hashSeed,
      stepTurn: stepTurn,
      advanceStridePhase: advanceStridePhase,
      calibrateSkeleton: calibrateSkeleton,
      sampleFootTrajectory: sampleFootTrajectory,
      solveLegIK: solveLegIK,
      computeWalkPose: computeWalkPose,
      computeWeightShift: computeWeightShift,
      computeBreathing: computeBreathing,
      computeGazeChain: computeGazeChain,
      computeEyeVergence: computeEyeVergence,
      computeSpeakerGesture: computeSpeakerGesture,
      computePressCycle: computePressCycle,
      computeSmokerCycle: computeSmokerCycle,
      rectOutsideDist: rectOutsideDist,
      resolvePalletJackPose: resolvePalletJackPose,
      isInsideBreakRoomLocal: isInsideBreakRoomLocal
    });
  })();

  // Saturday in the garage: Friday's grocery bag (thermos and photo) on the floor by the bench, after a played prologue.
  if (typeof window !== "undefined" && window.EPIPHANY_ACT1) window.EPIPHANY_ACT1.addStage(function (K) {
    const THREE = K.THREE;
    const bag = new THREE.Group(); K.group.add(bag);
    const part = function (w, h, d, color, x, y, z, opts) { const m = K.mesh(new THREE.BoxGeometry(w, h, d), K.mat(Object.assign({ color: color, roughness: 0.95 }, opts || {})), bag); m.position.set(x, y, z); };
    part(0.3, 0.32, 0.16, 0xc8b48a, 0, 0.16, 0);
    part(0.07, 0.1, 0.07, 0x2f6b4c, 0.05, 0.36, 0.02, { metalness: 0.6, roughness: 0.35 });
    const at = [K.anchor.bench[0] + 0.85, -2.05];
    bag.position.set(at[0], K.surfaceY(at[0], at[1]), at[1]); bag.rotation.y = 0.4;
    K.onTick(function () { const st = K.ctx.getState(); bag.visible = !!(st.prologue && st.prologue.phase === "done"); });
  });

  // ctx: { THREE, scene, camera, audio (AudioMgr), interactables, getState, setState, onHandOff }.
  // The game creates it when the state enters the prologue and calls update(dt, elapsed) every frame.
  function create(ctx) {
    const THREE = ctx.THREE, SIM = window.EPIPHANY_SIM;
    // ---------- A small kit: tweens on game time, owned meshes, E targets, lines ----------
    const owned = [];
    const own = function (x) { owned.push(x); return x; };
    const mat = function (o) { return own(new THREE.MeshStandardMaterial(o)); };
    const mesh = function (geo, m, parent) { const x = new THREE.Mesh(own(geo), m); x.castShadow = true; x.receiveShadow = true; if (parent) parent.add(x); return x; };
    const ease = function (k) { return k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2; };
    let tweens = [];
    const tween = function (dur, fn, done) { const t = { t: 0, dur: Math.max(0.0001, dur), fn: fn, done: done }; tweens.push(t); fn(0); return t; };
    const after = function (sec, fn) { tween(sec, function () {}, fn); };
    const canvasTex = function (w, h, draw) { const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d"), w, h); const t = own(new THREE.CanvasTexture(c)); t.colorSpace = THREE.SRGBColorSpace; return t; };
    const voiceLog = [];
    let lastLineAt = -1e9, runT = 0;
    const tickers = [];
    const items = [];
    let alive = true;
    const noticeCounts = {};
    let noticeSeq = 0;
    function sfx(key) { if (ctx.audio && ctx.audio.playSfx) ctx.audio.playSfx(key); }
    function showNotice(text, sec) {
      if (!text) return;
      const el = typeof document !== "undefined" ? document.getElementById("noticeLine") : null;
      if (!el) return;
      el.textContent = text;
      el.classList.remove("hidden");
      const seq = ++noticeSeq;
      after(sec || Math.max(3.4, String(text).length * 0.062), function () {
        if (seq === noticeSeq && el) el.classList.add("hidden");
      });
    }
    function hideNotice() {
      noticeSeq++;
      const el = typeof document !== "undefined" ? document.getElementById("noticeLine") : null;
      if (el) el.classList.add("hidden");
    }
    function pickNotice(key) {
      const n = STORY && STORY.PROLOGUE_NOTICES && STORY.PROLOGUE_NOTICES[key];
      if (!n) return "";
      if (Array.isArray(n)) {
        const idx = noticeCounts[key] || 0;
        noticeCounts[key] = idx + 1;
        return n[idx % n.length];
      }
      return n;
    }
    // Smoothly swings a hinged door open by deg degrees, holds, then closes back to its home angle.
    function swingDoor(door, deg, dur, holdSec) {
      if (!door) return;
      if (door.userData.doorHomeY === undefined) door.userData.doorHomeY = door.rotation.y;
      const home = door.userData.doorHomeY;
      const delta = (deg || -75) * Math.PI / 180;
      const tok = (door.userData.doorToken = (door.userData.doorToken || 0) + 1);
      tween(dur || 0.55, function (k) {
        if (door.userData.doorToken !== tok) return;
        door.rotation.y = home + delta * ease(k);
      }, function () {
        if (door.userData.doorToken !== tok) return;
        after(holdSec || 1.2, function () {
          if (door.userData.doorToken !== tok) return;
          tween(dur || 0.65, function (k) {
            if (door.userData.doorToken !== tok) return;
            door.rotation.y = home + delta * (1 - ease(k));
          });
        });
      });
    }
    const K = {
      THREE: THREE, ctx: ctx, SIM: SIM, mesh: mesh, mat: mat, after: after, tween: tween, ease: ease, canvasTex: canvasTex,
      scene: ctx.scene, camera: ctx.camera, debug: {},
      blip: function () { sfx("sfx_order_chime"); },
      burst: function () {},
      // Plays a story line through the audio engine; returns what the engine returns (false: a thought could not start).
      line: function (id, opts) {
        const line = STORY.LINES[id]; let r = false;
        if (line.kind === "p" && ctx.audio && ctx.audio.playThought) r = ctx.audio.playThought(id, line.text, opts);
        else if (ctx.audio && ctx.audio.playVoice) r = ctx.audio.playVoice(id, line.speaker || (line.kind === "n" ? "Narrator" : ""), line.text, opts);
        if (r !== false) { voiceLog.push(id); lastLineAt = runT; }
        return r;
      },
      addItem: function (def) { items.push(def); return def; },
      isPrologue: function () { return alive && ctx.getState().phase === "prologue"; },
      onTick: function (fn) { tickers.push(fn); }
    };
    const STORY = window.EPIPHANY_ACT1_STORY;
    const FP = function () { return window.__EPIPHANY__ && window.__EPIPHANY__.fp; };
    const box = function (w, h, d, color, x, y, z, parent, opts) {
      const mt = mat(Object.assign({ color: color, roughness: 0.85 }, opts || {})); mt.name = "act1_prologue";
      const m = mesh(new THREE.BoxGeometry(w, h, d), mt, parent);
      m.position.set(x, y, z); return m;
    };

    // ---------- Fade to black for the cuts ----------
    const fade = document.createElement("div");
    fade.style.cssText = "position:fixed;inset:0;background:#000;opacity:0;pointer-events:none;transition:opacity 0.9s;z-index:40";
    document.body.appendChild(fade);
    function fadeOut(then) { fade.style.opacity = "1"; after(1.1, then); }
    function fadeIn() { fade.style.opacity = "0"; }

    // ---------- Soft rising smoke wisps (lot smoker cigarette & exhale) ----------
    const smokePuffs = [];
    const smokeTex = K.canvasTex(64, 64, function (g, w, h) {
      const gr = g.createRadialGradient(w / 2, h / 2, 2, w / 2, h / 2, w / 2);
      gr.addColorStop(0, "rgba(218,226,236,0.44)");
      gr.addColorStop(0.5, "rgba(190,202,216,0.18)");
      gr.addColorStop(1, "rgba(175,188,204,0)");
      g.fillStyle = gr; g.fillRect(0, 0, w, h);
    });
    const smokeGeo = own(new THREE.PlaneGeometry(0.14, 0.14));
    function spawnSmoke(pos, scale, life, vx, vz, opacityScale) {
      if (!space || !space.props || smokePuffs.length >= 26) return;
      const op = 0.28 * (opacityScale || 1.0);
      const m = new THREE.MeshBasicMaterial({ map: smokeTex, transparent: true, opacity: op, depthWrite: false, side: THREE.DoubleSide });
      const sp = new THREE.Mesh(smokeGeo, m);
      sp.position.copy(pos);
      sp.scale.setScalar(scale || 0.45);
      space.props.add(sp);
      smokePuffs.push({ mesh: sp, mat: m, t: 0, life: life || 2.1, s0: scale || 0.45, opMax: op * 1.35, vx: vx || 0.04, vy: 0.18 + Math.random() * 0.07, vz: vz || -0.02 });
    }
    function clearSmoke() {
      for (let i = 0; i < smokePuffs.length; i++) {
        if (smokePuffs[i].mesh.parent) smokePuffs[i].mesh.parent.remove(smokePuffs[i].mesh);
        smokePuffs[i].mat.dispose();
      }
      smokePuffs.length = 0;
    }
    function tickSmoke(dt) {
      for (let i = smokePuffs.length - 1; i >= 0; i--) {
        const p = smokePuffs[i];
        p.t += dt;
        const k = p.t / p.life;
        if (k >= 1) {
          if (p.mesh.parent) p.mesh.parent.remove(p.mesh);
          p.mat.dispose();
          smokePuffs.splice(i, 1);
          continue;
        }
        p.mesh.position.x += (p.vx + Math.sin(runT * 2.1 + i) * 0.025) * dt;
        p.mesh.position.y += p.vy * dt;
        p.mesh.position.z += p.vz * dt;
        p.mesh.scale.setScalar(p.s0 * (1 + k * 2.4));
        p.mat.opacity = (p.opMax || 0.30) * Math.sin(Math.min(1, k * 3.2) * Math.PI * 0.5) * (1 - k);
        p.mesh.quaternion.copy(K.camera.quaternion);
      }
    }

    // ---------- Drive micro-interaction prompt (never touches #objText) ----------
    let driveHintEl = null;
    function setDriveHint(html) {
      if (typeof document === "undefined") return;
      if (!html) {
        if (driveHintEl) driveHintEl.classList.add("hidden");
        return;
      }
      if (!driveHintEl) {
        driveHintEl = document.createElement("div");
        driveHintEl.id = "proDriveHint";
        driveHintEl.className = "epiPrompt hidden";
        driveHintEl.style.cssText = "gap:8px;opacity:0.86;pointer-events:none;font-size:12px;";
        const host = document.querySelector(".epiR-bottom") || document.body;
        host.appendChild(driveHintEl);
      }
      if (driveHintEl.innerHTML !== html) driveHintEl.innerHTML = html;
      driveHintEl.classList.remove("hidden");
    }

    // ---------- Spaces ----------
    let space = null; // { id, mount, props }
    const local = {};
    // Names the stand-ins use that epi-plant's real models spell differently (or do not have): the nearest equivalent.
    const FALLBACK = {
      plant_entrance_time_clock: "plant_entrance_time_clock_display",
      plant_floor_out_conveyor: "plant_floor_conveyor_end",
      plant_floor_office_desk: "plant_floor_envelope" // the envelope lies on the desk
    };
    function node(name) {
      if (local.dynamicNodes && local.dynamicNodes[name]) return local.dynamicNodes[name];
      const n = space && space.mount.nodes;
      return (n && (n[name] || (FALLBACK[name] && n[FALLBACK[name]]))) || null;
    }
    function wp(name) { const o = node(name); const v = new THREE.Vector3(); if (o) o.getWorldPosition(v); return v; }
    function yawTo(from, to) { return Math.atan2(-(to.x - from.x), -(to.z - from.z)); }
    const PLANT = function () { return window.__EPIPHANY__ && window.__EPIPHANY__.plant; };
    function leaveSpace() {
      hideNotice();
      setDriveHint("");
      clearSmoke();
      dropClockLook();
      if (local.staticTub) { local.staticTub.visible = true; local.staticTub = null; }
      local.dynamicNodes = null;
      if (local.clockFocus) { local.clockFocus = false; if (FP() && FP().isFocused()) FP().exitFocus(); }
      if (FP() && FP().setHaulConstraint) FP().setHaulConstraint(null);
      if (FP() && FP().setDynamicColliders) FP().setDynamicColliders(null);
      if (drive) {
        ["tempLamp", "tempLampLight", "hazardL", "hazardR", "hazardIcon", "hazardLight"].forEach(function (k) {
          if (drive[k] && drive[k].parent) drive[k].parent.remove(drive[k]);
        });
      }
      people.length = 0; local.people = {};
      if (!space) return;
      if (space.plant) PLANT().exit(); else space.mount.dispose();
      K.scene.remove(space.props);
      Object.keys(hits).forEach(function (k) { delete hits[k]; });
      space = null;
    }
    // Mounts a space (asynchronously for epi-plant's real ones), builds its props, then calls then().
    // Serializes PLANT().enter calls so an in-flight night mount can never race or clobber a morning mount.
    let loading = 0;
    let plantEnterChain = Promise.resolve();
    let morningSkyFixing = false;
    function ensureMorningLotSky(mountHandle) {
      if (!alive || !space || space.id !== "plant_lot" || (phase !== "to_car" && phase !== "drive")) return;
      const sc = K.scene;
      if (!sc) return;
      const hasSkyTex = !!(sc.background && sc.background.isTexture);
      const darkColor = !!(sc.background && sc.background.isColor && (sc.background.r + sc.background.g + sc.background.b) < 0.45);
      if (hasSkyTex && (!sc.fog || sc.fog.color.r > 0.4)) return;
      if (!hasSkyTex && (darkColor || !sc.background)) {
        sc.background = new THREE.Color(0xc3c8cc);
        sc.backgroundIntensity = 1.0;
      }
      if (!sc.fog || sc.fog.color.r < 0.4) {
        sc.fog = new THREE.FogExp2(0xc3c8cc, 0.0019);
      }
      if (hasSkyTex || morningSkyFixing) return;
      const LOOKDEV = typeof window !== "undefined" ? window.EPIPHANY_LOOKDEV : null;
      const renderer = ctx.renderer || (window.__EPIPHANY__ && window.__EPIPHANY__.renderer) || null;
      if (!LOOKDEV || !LOOKDEV.loadHdrEquirectTexture) return;
      morningSkyFixing = true;
      const expectTicket = loading;
      LOOKDEV.loadHdrEquirectTexture({
        THREE: THREE, renderer: renderer, url: "assets/ibl/ibl_plant_overcast.hdr", hdrExposure: 0.9, maxRadiance: 64
      }).then(function (res) {
        morningSkyFixing = false;
        const tex = res && res.texture;
        if (!tex) return;
        if (!alive || ticketStale(expectTicket) || !space || space.id !== "plant_lot" || (phase !== "to_car" && phase !== "drive")) {
          tex.dispose();
          return;
        }
        own(tex);
        sc.background = tex;
        sc.backgroundIntensity = 1.0;
        sc.fog = new THREE.FogExp2(0xc3c8cc, 0.0019);
        if (renderer) {
          const pm = new THREE.PMREMGenerator(renderer);
          const rt = pm.fromEquirectangular(tex);
          pm.dispose();
          own(rt);
          sc.environment = rt.texture;
          sc.environmentIntensity = 0.75;
        }
      }, function () { morningSkyFixing = false; });
    }
    // Decodes a base64 collision clearance grid (bodyField / headField) once per space mount for O(1) queries.
    function unpackNavField(col) {
      if (!col || !col.bodyField || typeof atob !== "function") return null;
      function decode(b64) {
        if (!b64) return null;
        const bin = atob(b64);
        const out = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
        return out;
      }
      return {
        x0: col.x0, z0: col.z0, cell: col.cell, cols: col.cols, rows: col.rows,
        step: col.fieldStep || 0.01,
        body: decode(col.bodyField),
        head: decode(col.headField || col.bodyField),
        footprints: col.footprints || {}
      };
    }
    function sampleNavClearance(field, useHead, x, z) {
      if (!field) return 1.0;
      // plant_3d.js shiftCollision() already shifts x0, z0, and footprints into world space.
      const c = Math.floor((x - field.x0) / field.cell);
      const r = Math.floor((z - field.z0) / field.cell);
      if (c < 0 || c >= field.cols || r < 0 || r >= field.rows) return 0;
      const arr = useHead ? field.head : field.body;
      return arr ? arr[r * field.cols + c] * field.step : 1.0;
    }
    // 2D head-height wall occlusion raymarch (0.01 ms) so wayfinding chevrons never bleed through solid cinderblock walls
    // or closed locker banks. Samples strictly inside the segment (skipping the endpoint clearance margin).
    function isSpaceLineOccluded(a, b) {
      const f = space && space.navField;
      if (!f || !a || !b) return false;
      const dx = b.x - a.x, dz = b.z - a.z;
      const dist = Math.hypot(dx, dz);
      if (dist < 1.1) return false;
      const startD = 0.25, endD = Math.max(startD, dist - 0.55);
      const steps = Math.max(4, Math.ceil((endD - startD) / 0.16));
      for (let i = 0; i <= steps; i++) {
        const d = startD + (endD - startD) * (i / steps);
        const sx = a.x + (dx / dist) * d;
        const sz = a.z + (dz / dist) * d;
        if (sampleNavClearance(f, true, sx, sz) < 0.03) return true;
      }
      return false;
    }
    // Floor clearance query for the hauled pallet jack & parts box: ignores the vacated static plant_floor_tub
    // footprint once the box has been lifted off the floor, while enforcing exact solid clearance around low waist-high
    // static bins (plant_floor_full_tubs, plant_floor_allhands_pallets) and every press/rack/wall in bodyField.
    function floorClearanceForJack(x, z) {
      const f = space && space.navField;
      if (!f) return 1.0;
      const fps = f.footprints || {};
      let c = sampleNavClearance(f, false, x, z);
      const tubFp = fps.plant_floor_tub;
      if (tubFp && x >= tubFp[0] - 0.22 && x <= tubFp[2] + 0.22 && z >= tubFp[1] - 0.22 && z <= tubFp[3] + 0.22) {
        c = 0.60;
      }
      if (fps.plant_floor_full_tubs) {
        c = Math.min(c, BIOMECH.rectOutsideDist(x, z, fps.plant_floor_full_tubs));
      }
      if (fps.plant_floor_allhands_pallets) {
        c = Math.min(c, BIOMECH.rectOutsideDist(x, z, fps.plant_floor_allhands_pallets));
      }
      return c;
    }
    function ticketStale(t) { return t !== loading; }
    function enterSpace(id, then, opts) {
      leaveSpace();
      const ticket = ++loading, g = gen;
      const tod = (opts && opts.timeOfDay) || "night";
      // plant: mounted through __EPIPHANY__.plant (exit through it); real: epi-plant's model, not epi-logic's stand-in.
      const ready = function (m, plant) {
        if (ticket !== loading) {
          // Never call PLANT().exit() on a stale handle (that would destroy the newer active space).
          if (plant) {
            if (PLANT() && PLANT().space !== m && m && m.dispose) m.dispose();
          } else if (m && m.dispose) {
            m.dispose();
          }
          return;
        }
        const props = new THREE.Group(); props.name = "prologue_props_" + id; K.scene.add(props);
        space = { id: id, mount: m, props: props, plant: plant, real: plant && !m.standIn, timeOfDay: tod, at: runT, navField: unpackNavField(m && m.collision) };
        if (!plant) FP().setSpace({ collision: m.collision, spawn: m.spawn });
        if (id === "plant_lot" && tod === "morning") ensureMorningLotSky(m);
        try { BUILD[id](props); } catch (e) { console.error("[prologue] building " + id + ": " + (e && e.stack || e)); }
        if (FP() && FP().setDynamicColliders) FP().setDynamicColliders(getPeopleColliders);
        if (then && g === gen) then();
      };
      // The game's space table mounts epi-plant's model where plant_3d.js has one, and the stand-in otherwise.
      if (PLANT()) {
        plantEnterChain = plantEnterChain.then(function () {
          if (ticket !== loading || !alive) return null;
          return PLANT().enter(id, { timeOfDay: tod }).then(function (h) {
            if (h) ready(h, true);
            return h;
          });
        }).catch(function (e) { console.error("[prologue] " + id + " failed to mount: " + (e && e.stack || e)); });
      } else ready(window.EPIPHANY_PROLOGUE_STANDINS.mount(id, { THREE: THREE, scene: K.scene }), false);
    }
    // An invisible E target covering a node's meshes (or several nodes') in world space, padded by pad meters; null
    // if none has a mesh. Skips merged static batches (__mergedStatic) so a single named prop that was batched with
    // other rooms never expands into a building-wide hitbox.
    function hitOn(props, name, pad) {
      const bb = new THREE.Box3();
      [].concat(name).forEach(function (n) {
        const o = node(n);
        if (o && !(o.userData && o.userData.__mergedStatic) && meshUnder(o)) {
          o.updateWorldMatrix(true, true);
          bb.expandByObject(o);
        }
      });
      if (bb.isEmpty()) return null;
      bb.expandByScalar(pad);
      const size = bb.getSize(new THREE.Vector3()), c = bb.getCenter(new THREE.Vector3());
      const hb = box(size.x, size.y, size.z, 0x000000, c.x, c.y, c.z, props); hb.material.visible = false; hb.castShadow = false;
      return hb;
    }
    // An invisible E target at an explicit plant-local coordinate, sized w x h x d.
    function hitAtLocal(props, lx, ly, lz, w, h, d) {
      const p = toSpaceWorld(lx, lz, ly);
      const hb = box(w, h, d, 0x000000, p.x, p.y, p.z, props);
      hb.material.visible = false;
      hb.castShadow = false;
      return hb;
    }
    // An invisible E target at a node, offset, sized w x h x d.
    function hitAt(props, name, w, h, d, dy) {
      const hb = box(w, h, d, 0x000000, 0, dy || 0, 0, props); hb.material.visible = false;
      hb.castShadow = false; hb.position.add(wp(name));
      return hb;
    }
    const hits = {}; // anchor name -> the hit mesh in the current space
    function meshUnder(o) { let m = null; if (o) o.traverse(function (c) { if (!m && c.isMesh) m = c; }); return m; }

    // Builds the detailed Halvorsen Stamping photo ID card with navy woven lanyard and brushed metal clip.
    function buildBadgeProp(props, bd, facePos) {
      const badgeTex = K.canvasTex(512, 768, function (g, w, h) {
        // White PVC card body with realistic satin laminate tone (prevents washout under overhead light).
        g.fillStyle = "#e6e8ec"; g.fillRect(0, 0, w, h);
        // Subtle card border.
        g.strokeStyle = "#bcc3cc"; g.lineWidth = 8; g.strokeRect(4, 4, w - 8, h - 8);
        // Punched lanyard slot at top center.
        g.fillStyle = "#2b323c";
        g.beginPath(); g.roundRect(w / 2 - 46, 22, 92, 20, 10); g.fill();
        // Corporate navy header banner.
        g.fillStyle = "#162a48"; g.fillRect(16, 58, w - 32, 126);
        g.fillStyle = "#c88b2e"; g.fillRect(16, 184, w - 32, 14);
        g.fillStyle = "#ffffff"; g.textAlign = "center"; g.textBaseline = "middle";
        g.font = "bold 50px sans-serif"; g.fillText("HALVORSEN", w / 2, 108);
        g.font = "600 24px sans-serif"; g.fillStyle = "#cbd6e6"; g.fillText("STAMPING CO.", w / 2, 154);
        // Framed miniature ID portrait silhouette.
        const px = 44, py = 228, pw = 176, ph = 224;
        const pGrad = g.createLinearGradient(px, py, px, py + ph);
        pGrad.addColorStop(0, "#cfd7e2"); pGrad.addColorStop(1, "#aab5c4");
        g.fillStyle = pGrad; g.fillRect(px, py, pw, ph);
        g.strokeStyle = "#3a4a60"; g.lineWidth = 4; g.strokeRect(px, py, pw, ph);
        // Shoulders (navy work shirt).
        g.fillStyle = "#253852";
        g.beginPath();
        g.moveTo(px + 14, py + ph);
        g.quadraticCurveTo(px + 22, py + ph - 66, px + pw * 0.5, py + ph - 72);
        g.quadraticCurveTo(px + pw - 22, py + ph - 66, px + pw - 14, py + ph);
        g.closePath(); g.fill();
        // Collar and undershirt V.
        g.fillStyle = "#dfe3e8";
        g.beginPath(); g.moveTo(px + pw * 0.5 - 22, py + ph - 68); g.lineTo(px + pw * 0.5, py + ph - 34); g.lineTo(px + pw * 0.5 + 22, py + ph - 68); g.closePath(); g.fill();
        // Neck & head silhouette.
        g.fillStyle = "#b88d72";
        g.fillRect(px + pw * 0.5 - 18, py + ph - 94, 36, 32);
        g.fillStyle = "#c99c80";
        g.beginPath(); g.ellipse(px + pw * 0.5, py + 94, 40, 49, 0, 0, Math.PI * 2); g.fill();
        // Short cropped salt-and-pepper hair.
        g.fillStyle = "#524c48";
        g.beginPath(); g.ellipse(px + pw * 0.5, py + 62, 41, 24, 0, Math.PI, Math.PI * 2); g.fill();
        // Subtle facial features (brows/shadow).
        g.fillStyle = "#6e5546";
        g.fillRect(px + pw * 0.5 - 24, py + 84, 16, 4);
        g.fillRect(px + pw * 0.5 + 8, py + 84, 16, 4);
        // Employee identity block on right of portrait.
        g.textAlign = "left";
        g.fillStyle = "#141a22"; g.font = "bold 42px sans-serif";
        g.fillText("ROGER H.", 244, 272);
        g.fillStyle = "#2b4a72"; g.font = "bold 24px sans-serif";
        g.fillText("PRESS", 244, 324);
        g.fillText("OPERATOR", 244, 354);
        g.fillStyle = "#3f4956"; g.font = "bold 25px monospace";
        g.fillText("EMP #1147", 244, 410);
        g.fillStyle = "#646f7d"; g.font = "600 20px sans-serif";
        g.fillText("LINE 4  |  1ST", 244, 444);
        // Divider line.
        g.fillStyle = "#cfd5dd"; g.fillRect(36, 484, w - 72, 4);
        // Facility access tag.
        g.textAlign = "center"; g.fillStyle = "#2c3848"; g.font = "bold 22px sans-serif";
        g.fillText("PLANT FLOOR ACCESS  -  ZONE A", w / 2, 526);
        // Barcode block.
        const bx = 56, by = 564, bw = w - 112, bh = 116;
        g.fillStyle = "#ffffff"; g.fillRect(bx - 8, by - 8, bw + 16, bh + 52);
        const bars = [3, 1, 2, 4, 1, 2, 1, 3, 2, 1, 4, 1, 2, 2, 1, 3, 1, 2, 3, 1, 2, 4, 1, 1, 3, 2, 1, 3, 2, 1, 2, 3, 1, 4, 2, 1, 2, 1, 3];
        let cx = bx;
        g.fillStyle = "#111316";
        for (let i = 0; i < bars.length && cx < bx + bw; i++) {
          const run = bars[i] * 5.2;
          if (i % 2 === 0) g.fillRect(cx, by, Math.min(run, bx + bw - cx), bh);
          cx += run;
        }
        g.fillStyle = "#1b2128"; g.font = "bold 24px monospace";
        g.fillText("* 1 1 4 7 - 0 4 *", w / 2, by + bh + 26);
      });
      const lanyardTex = K.canvasTex(128, 64, function (g, w, h) {
        g.fillStyle = "#13233e"; g.fillRect(0, 0, w, h);
        g.strokeStyle = "rgba(180,200,235,0.14)"; g.lineWidth = 2;
        for (let x = -h; x < w + h; x += 6) {
          g.beginPath(); g.moveTo(x, 0); g.lineTo(x + h, h); g.stroke();
        }
        g.fillStyle = "rgba(218,226,238,0.32)"; g.font = "bold 16px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
        g.fillText("HALVORSEN", w / 2, h / 2);
      });
      lanyardTex.wrapS = THREE.RepeatWrapping; lanyardTex.wrapT = THREE.RepeatWrapping; lanyardTex.repeat.set(6, 1);

      const grp = new THREE.Group();
      grp.name = "prologue_halvorsen_badge";
      grp.position.copy(bd);
      if (facePos) grp.rotation.y = Math.atan2(facePos.x - bd.x, facePos.z - bd.z) + 0.16;
      props.add(grp);

      // Clear rigid holder rim + printed PVC card.
      const edgeMat = mat({ color: 0xdce0e6, roughness: 0.48, metalness: 0.04 });
      const topMat = mat({ color: 0xf4f4f4, map: badgeTex, roughness: 0.52, metalness: 0.02 });
      const backMat = mat({ color: 0xd0d5dc, roughness: 0.5 });
      const card = new THREE.Mesh(own(new THREE.BoxGeometry(0.062, 0.0028, 0.094)), [edgeMat, edgeMat, topMat, backMat, edgeMat, edgeMat]);
      card.position.set(0, 0.0022, 0); card.castShadow = true; card.receiveShadow = true;
      grp.add(card);

      // Matte protective sleeve rim slightly framing the card.
      const holderMat = mat({ color: 0xd0d8e2, roughness: 0.25, metalness: 0.1, transparent: true, opacity: 0.42 });
      const holder = mesh(new THREE.BoxGeometry(0.066, 0.0020, 0.098), holderMat, grp);
      holder.position.set(0, 0.0014, 0);

      // Brushed metal alligator clip, swivel ring, and slotted strap tab at card top (-z).
      const clipMat = mat({ color: 0xc9cfd6, metalness: 0.86, roughness: 0.26 });
      const strapMat = mat({ color: 0xd8dde4, roughness: 0.45, metalness: 0.08 });
      const strap = mesh(new THREE.BoxGeometry(0.012, 0.0038, 0.018), strapMat, grp);
      strap.position.set(0, 0.0042, -0.049);
      const snap = mesh(new THREE.CylinderGeometry(0.0036, 0.0036, 0.0045, 12), clipMat, grp);
      snap.position.set(0, 0.0052, -0.049);
      const jaw = mesh(new THREE.BoxGeometry(0.011, 0.0072, 0.024), clipMat, grp);
      jaw.position.set(0, 0.0062, -0.066);
      const ring = mesh(new THREE.TorusGeometry(0.0075, 0.0016, 8, 18), clipMat, grp);
      ring.rotation.x = Math.PI / 2;
      ring.position.set(0, 0.0055, -0.082);

      // Dark navy woven lanyard loop draped naturally on the desk surface from the clip ring.
      const curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(0.0, 0.0052, -0.088),
        new THREE.Vector3(0.038, 0.0048, -0.118),
        new THREE.Vector3(0.105, 0.0046, -0.092),
        new THREE.Vector3(0.132, 0.0046, -0.022),
        new THREE.Vector3(0.092, 0.0050, 0.048),
        new THREE.Vector3(0.045, 0.0054, 0.012),
        new THREE.Vector3(0.048, 0.0048, -0.056),
        new THREE.Vector3(0.006, 0.0052, -0.088)
      ]);
      const lanMat = mat({ color: 0xffffff, map: lanyardTex, roughness: 0.88, metalness: 0.02 });
      const lanGeo = own(new THREE.TubeGeometry(curve, 56, 0.0046, 8, false));
      lanGeo.scale(1, 0.42, 1); // flattened woven ribbon profile
      const lanyard = new THREE.Mesh(lanGeo, lanMat);
      lanyard.position.y = 0.0022;
      lanyard.castShadow = true; lanyard.receiveShadow = true;
      grp.add(lanyard);
      return grp;
    }

    // Helper: convert plant-local (x, z) to world coordinates when real model is mounted.
    function toSpaceWorld(x, z, y) {
      if (space && space.mount && space.mount.toWorld) {
        const w = space.mount.toWorld(x, z);
        return new THREE.Vector3(w.x, y || 0, w.z);
      }
      return new THREE.Vector3(x, y || 0, z);
    }

    // Spawns the smoking coworker + 2 arriving shift coworkers in the 5:41 AM lot.
    function buildLotLife(props) {
      if (phase !== "lot") return;
      local.people = local.people || {};
      const smNode = node("plant_lot_coworker_smoker");
      if (smNode) {
        const smAt = wp("plant_lot_coworker_smoker");
        const door = wp("plant_lot_entrance_door");
        const yaw = space.real ? -1.05 : Math.atan2(door.x - smAt.x, door.z - smAt.z);
        const sm = figure(props, "smoker", smAt, yaw, { isSmoker: true, smokePhase: 4.2, baseYaw: yaw });
        local.smoker = sm;
        local.people.smoker = sm;
      }
      // Two arriving first-shift coworkers walking from parked cars into the staff entrance door.
      const door = wp("plant_lot_entrance_door");
      const lotDoorNode = node("plant_lot_entrance_door");
      const openDeg = (lotDoorNode && lotDoorNode.userData && isFinite(lotDoorNode.userData.openYawDeg)) ? lotDoorNode.userData.openYawDeg * 0.76 : -75;
      function launchLotWalker(who, pts, speed, delaySec, loopPts) {
        const startAt = pts[0].clone();
        const g = figure(props, who, startAt, 0);
        g.visible = false;
        local.people[who] = g;
        function runLeg(wayPts, waitSec) {
          later(waitSec, function () {
            if (!space || space.id !== "plant_lot" || phase !== "lot") return;
            g.position.copy(wayPts[0]);
            if (wayPts.length > 1) {
              g.rotation.y = Math.atan2(wayPts[1].x - wayPts[0].x, wayPts[1].z - wayPts[0].z);
            }
            g.visible = true;
            const approach = wayPts.slice(1, wayPts.length - 1);
            const inside = wayPts[wayPts.length - 1];
            walkPerson(g, approach, speed, function () {
              if (!space || space.id !== "plant_lot" || phase !== "lot") return;
              // Pause cleanly short of the outward-swinging steel door, swipe badge, wait for the door
              // to finish swinging open, and only then step through the open threshold (zero door clipping).
              g.userData.faceYaw = Math.PI;
              g.userData.badgeSwipeUntil = runT + 0.45;
              later(0.36, function () {
                if (!space || space.id !== "plant_lot" || phase !== "lot") return;
                swingDoor(lotDoorNode, openDeg, 0.44, 1.85);
                later(0.46, function () {
                  if (!space || space.id !== "plant_lot" || phase !== "lot") return;
                  const threshold = inside.clone();
                  threshold.z += 0.85;
                  walkPerson(g, [threshold, inside], speed * 0.95, function () {
                    g.visible = false;
                    if (loopPts) runLeg(loopPts, 7.5);
                  });
                });
              });
            });
          });
        }
        runLeg(pts, delaySec);
      }
      if (space.real) {
        // Pair of arriving shift coworkers walking cleanly across the well-lit open dawn asphalt lane & central
        // crosswalk directly in Roger's sightline (clear of the silver sedan), stopping short of the 0.96 m door arc.
        launchLotWalker("lot_walker_1", [
          toSpaceWorld(-13.8, 13.6), toSpaceWorld(-8.8, 12.6), toSpaceWorld(-4.6, 10.2), toSpaceWorld(-2.0, 5.4), toSpaceWorld(-0.15, 2.25), toSpaceWorld(0.42, 1.32), toSpaceWorld(0.0, -0.60)
        ], 1.16, 0.0, [
          toSpaceWorld(-16.2, 14.0), toSpaceWorld(-12.8, 13.4), toSpaceWorld(-8.8, 12.6), toSpaceWorld(-4.6, 10.2), toSpaceWorld(-2.0, 5.4), toSpaceWorld(-0.15, 2.25), toSpaceWorld(0.42, 1.32), toSpaceWorld(0.0, -0.60)
        ]);
        launchLotWalker("lot_walker_2", [
          toSpaceWorld(-15.0, 12.7), toSpaceWorld(-9.9, 11.8), toSpaceWorld(-5.6, 9.5), toSpaceWorld(-3.1, 4.9), toSpaceWorld(-0.75, 2.45), toSpaceWorld(0.45, 1.35), toSpaceWorld(0.0, -0.60)
        ], 1.07, 0.15, [
          toSpaceWorld(-17.4, 13.1), toSpaceWorld(-13.8, 12.5), toSpaceWorld(-9.9, 11.8), toSpaceWorld(-5.6, 9.5), toSpaceWorld(-3.1, 4.9), toSpaceWorld(-0.75, 2.45), toSpaceWorld(0.45, 1.35), toSpaceWorld(0.0, -0.60)
        ]);
      } else {
        const car = wp("plant_lot_car_spot");
        const mid1 = car.clone().lerp(door, 0.38).setY(0);
        const mid2 = car.clone().lerp(door, 0.72).setY(0);
        const inDoor = door.clone().setY(0);
        launchLotWalker("lot_walker_1", [mid1.clone().add(new THREE.Vector3(2.2, 0, 0)), mid2, inDoor.clone().add(new THREE.Vector3(0.40, 0, 1.35)), inDoor], 1.15, 0.25, null);
        launchLotWalker("lot_walker_2", [mid1.clone().add(new THREE.Vector3(5.5, 0, -1.0)), mid2.clone().add(new THREE.Vector3(2.4, 0, 0)), inDoor.clone().add(new THREE.Vector3(0.42, 0, 1.35)), inDoor], 1.05, 4.6, null);
      }
    }

    // Spawns 1 to 2 shift coworkers walking down the corridor to punch in and enter the press floor.
    function buildCorridorWalkers(props) {
      if (!space.real || (phase !== "locker_room" && phase !== "clock_in")) return;
      local.people = local.people || {};
      const doorR = node("plant_entrance_door_floor_r");
      const openDeg = (doorR && doorR.userData && isFinite(doorR.userData.openDeg)) ? doorR.userData.openDeg * 0.78 : -72;
      function launchCorridorWalker(who, pts, speed, delaySec, punchText, afterPunchDest) {
        const g = figure(props, who, pts[0], 0);
        g.visible = false;
        local.people[who] = g;
        later(delaySec, function () {
          if (!space || space.id !== "plant_entrance") return;
          if (phase !== "locker_room" && phase !== "clock_in") return;
          g.position.copy(pts[0]);
          if (pts.length > 1) {
            g.rotation.y = Math.atan2(pts[1].x - pts[0].x, pts[1].z - pts[0].z);
          }
          g.visible = true;
          walkPerson(g, pts.slice(1), speed, function () {
            if (!space || space.id !== "plant_entrance") return;
            // Face the Krellman time clock (+x), raise badge hand to punch in, flash display, then walk down the corridor.
            g.userData.faceYaw = Math.PI / 2;
            g.userData.badgeSwipeUntil = runT + 1.20;
            later(0.52, function () {
              if (!space || space.id !== "plant_entrance") return;
              if (!local.clocking) {
                flashClock(punchText);
                const pose = FP() && FP().getPose();
                const tc = wp("plant_entrance_time_clock");
                if (pose && Math.hypot(pose.x - tc.x, pose.z - tc.z) < 16) sfx("sfx_order_chime");
              }
              later(0.82, function () {
                if (!space || space.id !== "plant_entrance") return;
                if (afterPunchDest === "locker") {
                  walkPerson(g, [toSpaceWorld(0.22, -11.5), toSpaceWorld(7.5, -11.5), toSpaceWorld(16.8, -11.5)], speed, function () {
                    g.visible = false;
                  });
                } else {
                  walkPerson(g, [toSpaceWorld(0.05, -15.55)], speed, function () {
                    if (!space || space.id !== "plant_entrance") return;
                    swingDoor(doorR, openDeg, 0.45, 1.25);
                    walkPerson(g, [toSpaceWorld(0.05, -17.35)], speed, function () {
                      g.visible = false;
                    });
                  });
                }
              });
            });
          });
        });
      }
      if (phase === "locker_room") {
        // Coworker walks through the vestibule just ahead of Roger, punches in at the Krellman clock, then heads down the locker corridor.
        launchCorridorWalker("corridor_1", [
          toSpaceWorld(-0.14, -8.8), toSpaceWorld(0.18, -13.15)
        ], 1.12, 0.1, "IN 05:44", "locker");
        launchCorridorWalker("corridor_2", [
          toSpaceWorld(-0.18, -6.2), toSpaceWorld(0.18, -13.15)
        ], 1.15, 7.6, "IN 05:45", "floor");
      } else if (phase === "clock_in") {
        // Coworker punches in at the Krellman time clock just ahead of Roger and steps through onto the press floor.
        launchCorridorWalker("corridor_1", [
          toSpaceWorld(3.4, -11.5), toSpaceWorld(0.24, -11.5), toSpaceWorld(0.18, -13.15)
        ], 1.16, 0.25, "IN 05:54", "floor");
      }
    }

    const BUILD = {
      plant_lot: function (props) {
        local.lotSeat = node("plant_lot_player_seat");
        // PR04: the whole door and its frame (the hinge node sits at the floor, so a box there covered only the
        // lower half); a stand-in's empty node gets a door-sized box raised off the ground.
        hits.plant_lot_entrance_door = hitOn(props, ["plant_lot_entrance_door", "plant_lot_door_frame"], 0.15) || hitAt(props, "plant_lot_entrance_door", 1.4, 2.2, 0.4, 1.1);
        // The car's own driver door panel (padded), so the prompt shows wherever the player stands at the door.
        hits.plant_lot_car_door = hitOn(props, "car_door_fl", 0.15) || hitAt(props, "plant_lot_car_door", 0.3, 1.0, 1.2);
        // Living lot: smoking coworker + arriving shift walkers + non-blocking micro-interactions.
        buildLotLife(props);
        if (phase === "lot") {
          if (node("plant_lot_coworker_smoker")) {
            hits.plant_lot_smoker = hitAt(props, "plant_lot_coworker_smoker", 1.0, 1.85, 1.0, 0.92);
          }
          hits.plant_lot_notice = hitOn(props, ["plant_lot_sign_0", "plant_lot_sign_1", "plant_lot_sign_2"], 0.06);
          if (!hits.plant_lot_notice && node("plant_lot_entrance_door")) {
            const d = wp("plant_lot_entrance_door");
            const nb = box(0.5, 0.7, 0.2, 0x000000, d.x + 1.55, 1.45, d.z + 0.08, props); nb.material.visible = false; nb.castShadow = false;
            hits.plant_lot_notice = nb;
          }
          // Car thermos on center console & dash micro-interaction while seated in the lot.
          const sh = node("car_shifter") || node("car_gauge_temp");
          if (sh) {
            const sp = wp(node("car_shifter") ? "car_shifter" : "car_gauge_temp");
            const th = new THREE.Group(); th.name = "prologue_car_thermos";
            th.position.set(sp.x + 0.14, sp.y + 0.14, sp.z - 0.12);
            props.add(th);
            mesh(new THREE.CylinderGeometry(0.042, 0.042, 0.22, 14), mat({ color: 0x2c6448, metalness: 0.45, roughness: 0.38 }), th).position.y = 0.11;
            mesh(new THREE.CylinderGeometry(0.044, 0.044, 0.055, 14), mat({ color: 0xc2c7ce, metalness: 0.78, roughness: 0.28 }), th).position.y = 0.245;
            local.carThermos = th;
            const hb = box(0.28, 0.28, 0.28, 0x000000, th.position.x, th.position.y + 0.12, th.position.z, props);
            hb.material.visible = false; hb.castShadow = false;
            hits.plant_lot_dash = hb;
          }
        }
      },
      plant_entrance: function (props) {
        // The display and the flyer are meshes in epi-plant's model (UVs 0..1); empty anchors in a stand-in.
        const disp = meshUnder(node("plant_entrance_time_clock_display"));
        // glTF UVs want flipY false; the stand-in's plane keeps the canvas default.
        if (disp) { clockTex.flipY = false; clockTex.needsUpdate = true; disp.material = new THREE.MeshBasicMaterial({ map: clockTex, toneMapped: false }); }
        else { const c = wp("plant_entrance_time_clock_display"); const f = mesh(new THREE.PlaneGeometry(0.13, 0.05), new THREE.MeshBasicMaterial({ map: clockTex }), props); f.position.set(c.x, c.y, c.z + 0.01); }
        drawClock();
        const fm = meshUnder(node("plant_entrance_flyer"));
        if (fm) { flyerTex.flipY = false; flyerTex.needsUpdate = true; fm.material = mat({ map: flyerTex, roughness: 0.9 }); local.flyer = fm; }
        else { const fl = wp("plant_entrance_flyer"); const paper = mesh(new THREE.PlaneGeometry(0.22, 0.28), mat({ map: flyerTex, roughness: 0.9 }), props); paper.position.set(fl.x, fl.y, fl.z + 0.01); local.flyer = paper; }
        // The locker door: epi-plant's pivot turns by userData.openDeg; a stand-in gets a door of ours.
        const lk = node("plant_entrance_locker");
        if (lk && meshUnder(lk) && lk.userData.openDeg !== undefined && !lk.isMesh) { local.lockerPivot = lk; local.lockerOpen = lk.userData.openDeg * Math.PI / 180; }
        else {
          const lkp = wp("plant_entrance_locker");
          const pivot = new THREE.Group(); pivot.position.set(lkp.x - 0.3, lkp.y, lkp.z - 0.285); props.add(pivot);
          box(0.58, 1.76, 0.03, 0x60728a, 0.29, 0, 0, pivot, { metalness: 0.6, roughness: 0.4 });
          local.lockerPivot = pivot; local.lockerOpen = -1.6;
          const l = new THREE.PointLight(0xf2f4ff, 10, 9, 2); l.position.set(lkp.x + 2, 2.8, lkp.z - 1.2); props.add(l); // stand-ins have no lights of their own
        }
        local.lockerHome = local.lockerPivot.rotation.y;
        // E targets on the things themselves (their world bounds, padded so the face is within reach of where the
        // player can stand); a stand-in's empty node gets a box raised off the floor.
        hits.plant_entrance_time_clock = hitOn(props, "plant_entrance_time_clock", 0.12) || hitAt(props, "plant_entrance_time_clock", 0.4, 0.5, 0.4, 1.4);
        hits.plant_entrance_locker = hitOn(props, "plant_entrance_locker", 0.25) || hitAt(props, "plant_entrance_locker", 0.7, 1.8, 0.7, 0.9);
        hits.plant_entrance_flyer = hitOn(props, "plant_entrance_flyer", 0.14) || hitAt(props, "plant_entrance_flyer", 0.36, 0.42, 0.2, 0);
        // Optional non-blocking entrance & locker micro-interactions.
        hits.plant_entrance_safety = hitOn(props, ["plant_entrance_safety_board", "plant_entrance_safety_board_text"], 0.10) ||
          (node("plant_entrance_bulletin_board") ? hitAt(props, "plant_entrance_bulletin_board", 0.24, 0.56, 1.36, 0.82) : null);
        hits.plant_entrance_coffee = hitOn(props, ["plant_brk_coffee_pot", "plant_brk_coffee_body"], 0.12) ||
          hitAtLocal(props, -3.35, 1.05, -10.64, 0.42, 0.44, 0.42);
        hits.plant_entrance_break_window = hitOn(props, "plant_int_break_window_glass", 0.08) ||
          hitAtLocal(props, -1.10, 1.55, -8.50, 0.22, 1.16, 2.46);
        if (node("plant_entrance_locker_photo")) hits.plant_entrance_locker_photo = hitOn(props, "plant_entrance_locker_photo", 0.06) || hitAt(props, "plant_entrance_locker_photo", 0.18, 0.2, 0.14);
        if (node("plant_entrance_locker_thermos")) hits.plant_entrance_locker_thermos = hitOn(props, "plant_entrance_locker_thermos", 0.06) || hitAt(props, "plant_entrance_locker_thermos", 0.16, 0.26, 0.16);
        if (phase === "locker_room") buildLockerCrew(props);
        if (phase === "all_hands") buildBreakRoomAllHands(props);
        if (phase === "clock_in" && local.lockerPivot) {
          // Leave locker slightly ajar after changing so Roger can inspect his photo & thermos if he looks back.
          local.lockerPivot.rotation.y = local.lockerHome + local.lockerOpen * 0.62;
        }
        buildCorridorWalkers(props);
      },
      plant_floor: function (props) {
        const M = space.mount, real = space.real;
        local.dynamicNodes = {};
        // The out-conveyor: brackets emerge from Press 4's die down an angled steel chute onto the full belt.
        const conv = wp("plant_floor_out_conveyor"), tub = wp("plant_floor_tub");
        const end = node("plant_floor_conveyor_end") ? wp("plant_floor_conveyor_end") : conv.clone().add(new THREE.Vector3(-0.1, 0.92 - conv.y, -0.05));
        const from = node("plant_floor_part_spawn") ? wp("plant_floor_part_spawn") : end.clone().add(new THREE.Vector3(-1.6, 0, 0));
        const convDir = end.clone().sub(from).setY(0);
        if (convDir.lengthSq() > 1e-6) convDir.normalize(); else convDir.set(1, 0, 0);
        const convSide = new THREE.Vector3(-convDir.z, 0, convDir.x);
        const chuteNode = space.mount.nodes && space.mount.nodes.plant_floor_press_4_chute;
        const beltEntry = real
          ? (chuteNode ? toSpaceWorld(14.04, -36.0, 0.866) : from.clone().addScaledVector(convDir, -0.25))
          : from.clone();
        if (!chuteNode) beltEntry.y = end.y - 0.009;
        const dieExit = real
          ? (chuteNode ? toSpaceWorld(12.22, -36.0, 1.25) : from.clone().addScaledVector(convDir, -2.05))
          : from.clone().addScaledVector(convDir, -1.25);
        if (!chuteNode) dieExit.y = end.y + (real ? 0.45 : 0.28);
        local.convEnd = end;
        local.convDir = convDir;
        local.convSide = convSide;
        local.convBaseYaw = Math.atan2(-convDir.z, convDir.x);
        local.beltEntry = beltEntry;
        local.dieExit = dieExit;
        local.beltStartS = beltEntry.clone().sub(end).dot(convDir);
        local.conveyor = [];
        local.chuteParts = [];
        local.partSeed = 0;
        local.ramPrevY = null;
        local.ramFalling = false;
        local.ramSeenMotion = false;
        local.ramFallbackT = 0;

        // Build angled brushed-steel discharge chute bridging Press 4's die opening onto the rear of the belt
        // only when the GLB does not already include plant_floor_press_4_chute.
        if (!chuteNode) {
          local.chuteGroup = buildDischargeChute(props, dieExit, beltEntry, convDir);
        }

        // Populate the full belt from the front stop back toward the chute entry with natural per-bracket
        // spacing, lateral offset, and yaw jitter so stamped steel brackets look freshly stamped instead of cloned.
        const beltSList = [];
        for (let s = BELT_LEAD_STOP, idx = 0; s >= local.beltStartS + 0.52; idx++) {
          const pv = partVariation(idx);
          beltSList.push(idx === 0 ? s : s + pv.gap * 0.45);
          s -= BELT_SPACING + pv.gap;
        }
        beltSList.reverse(); // rear [0] to lead [length - 1]
        for (let i = 0; i < beltSList.length; i++) {
          const item = spawnBeltBracket(props, beltSList[i], i);
          local.conveyor.push(item);
        }

        // Movable corrugated steel parts box at Press 4's tub spot: hide the static GLB tub so lifting leaves no ghost.
        const rawTubPos = tub.distanceTo(end) < 4
          ? new THREE.Vector3(tub.x, 0, tub.z)
          : wp("plant_floor_station").add(new THREE.Vector3(convDir.z, 0, -convDir.x).multiplyScalar(0.8)).setY(0);
        local.tubPos = rawTubPos;
        const staticTub = node("plant_floor_tub");
        if (staticTub && meshUnder(staticTub)) {
          local.staticTub = staticTub;
          staticTub.visible = false;
        }
        local.tubGroup = buildPartsBox(props, rawTubPos);
        local.dynamicNodes.plant_floor_parts_box = local.tubGroup;

        // Cross-plant Shipping / Staging drop-off bay: placed across the far west side of the main aisle
        // (-14.8, -30.2, ~34.6 m from Press 4's tub) so hauling the loaded pallet jack carries Roger right past
        // Press 3 (Hector), Press 2 (Marek), Press 1 (Devon), Dale's rack patrol, Coil Cradle, Crane, and Forklift.
        const mountNodes = space.mount.nodes || {};
        const glbStagingNode = mountNodes.plant_floor_staging_bay || mountNodes.plant_floor_staging_drop || null;
        const stagingPos = real
          ? toSpaceWorld(-14.8, -30.2, 0)
          : rawTubPos.clone().add(new THREE.Vector3(-4.0, 0, -3.2)).setY(0);

        // Safety-yellow manual pallet jack: park inside the painted Press 4 parking box [19.2..20.9, -32.7..-31.0]
        // when on the upgraded GLB, else in the verified open aisle clear of Press 4's station and tub.
        const jackParkPos = real
          ? (glbStagingNode ? toSpaceWorld(20.05, -31.85, 0) : toSpaceWorld(21.45, -36.25, 0))
          : rawTubPos.clone().add(new THREE.Vector3(2.1, 0, -0.4)).setY(0);
        const jackParkYaw = yawTo(jackParkPos, rawTubPos);
        local.jackParkPos = jackParkPos;
        local.jackParkYaw = jackParkYaw;
        local.jackGroup = buildPalletJack(props, jackParkPos, jackParkYaw);
        local.dynamicNodes.plant_floor_pallet_jack = local.jackGroup;

        local.stagingPos = stagingPos;
        local.stagingGroup = buildStagingBay(props, stagingPos, true);
        local.dynamicNodes.plant_floor_staging_bay = local.stagingGroup;

        // Wall clocks: sync both the east GLB wall clock and a crisp west-wall 9:00 industrial clock facing +X
        // right ahead of the far west Staging bay so the 9:00 clock-look beat frames cleanly with zero 180-deg spin.
        local.wallClocks = [];
        const glbClockNode = mountNodes.plant_floor_wall_clock || null;
        const glbHandsNode = mountNodes.plant_floor_wall_clock_hands || null;
        if (glbHandsNode) glbHandsNode.visible = false;
        if (glbClockNode && meshUnder(glbClockNode)) {
          glbClockNode.updateWorldMatrix(true, true);
          const cb = new THREE.Box3().setFromObject(glbClockNode);
          const cc = cb.getCenter(new THREE.Vector3());
          const facePos = new THREE.Vector3(cb.min.x - 0.026, cc.y, cc.z);
          local.wallClockGroup = buildWallClock(props, facePos, -Math.PI / 2, { overlay: true, radius: 0.354 });
          local.wallClockFace = local.wallClockFace || glbClockNode;
        } else {
          const clockPos = glbClockNode
            ? wp("plant_floor_wall_clock")
            : (real ? toSpaceWorld(25.92, -28.6, 3.15) : stagingPos.clone().add(new THREE.Vector3(0, 3.15, -3.4)));
          const clockYaw = glbClockNode ? glbClockNode.rotation.y : (real ? -Math.PI / 2 : 0);
          local.wallClockGroup = buildWallClock(props, clockPos, clockYaw);
          local.dynamicNodes.plant_floor_wall_clock = local.wallClockFace || local.wallClockGroup;
        }
        if (real) {
          // West-bay 9:00 industrial clock mounted cleanly on the west wall directly in Roger's sightline at Staging.
          const westClockPos = toSpaceWorld(-25.85, -30.2, 3.75);
          local.westWallClockGroup = buildWallClock(props, westClockPos, Math.PI / 2, { radius: 0.56 });
          local.dynamicNodes.plant_floor_wall_clock = local.wallClockFace || local.westWallClockGroup;
        }
        syncWallClock(0);

        // If entering after the press shift (e.g. jumpTo / resume on all_hands or later), show the box already staged.
        if (!isPress(phase)) {
          local.tubGroup.position.set(stagingPos.x, 0.14, stagingPos.z);
          local.jackGroup.position.set(stagingPos.x + (real ? 1.45 : 1.35), 0, stagingPos.z - 0.1);
          local.jackGroup.rotation.y = yawTo(local.jackGroup.position, stagingPos);
        }

        const convHitPos = end.clone().addScaledVector(convDir, -0.22);
        hits.plant_floor_out_conveyor = box(0.72, 0.34, 0.84, 0x000000, convHitPos.x, end.y + 0.08, convHitPos.z, props);
        hits.plant_floor_out_conveyor.material.visible = false;
        hits.plant_floor_pallet_jack = box(1.3, 1.35, 1.6, 0x000000, jackParkPos.x, 0.68, jackParkPos.z, props);
        hits.plant_floor_pallet_jack.material.visible = false;
        hits.plant_floor_parts_box = box(1.25, 1.0, 1.45, 0x000000, rawTubPos.x, 0.5, rawTubPos.z, props);
        hits.plant_floor_parts_box.material.visible = false;
        hits.plant_floor_staging_bay = box(2.2, 1.3, 2.2, 0x000000, stagingPos.x, 0.65, stagingPos.z, props);
        hits.plant_floor_staging_bay.material.visible = false;
        // The andon and the presses: epi-plant's controls on the real floor, lit cylinders on the stand-in.
        if (M.setAndon) local.andonCtl = M;
        else {
          const an = wp("plant_floor_andon");
          local.andon = [0x2ecc55, 0xe0a020, 0xd03028].map(function (c, i) {
            const m = mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.16, 16), new THREE.MeshStandardMaterial({ color: c, emissive: c, emissiveIntensity: i === 0 ? 2.2 : 0.05 }), props);
            m.position.set(an.x, an.y + i * 0.17, an.z); return m;
          });
        }
        // Linda (the seated figure, in her chair facing the player's) and Dale are crew_workers.glb people.
        local.people = {};
        if (meshUnder(node("plant_floor_linda"))) local.linda = node("plant_floor_linda");
        else {
          const lp = wp("plant_floor_linda").setY(0), cp = node("plant_floor_office_chair_player") ? wp("plant_floor_office_chair_player") : wp("plant_floor_office_desk");
          local.linda = figure(props, "linda", lp, Math.atan2(cp.x - lp.x, cp.z - lp.z));
          local.people.linda = local.linda;
        }
        local.dale = figure(props, "dale", wp("plant_floor_dale_start").setY(0), 0, { holdsClipboard: true, idlePose: "dale_office" });
        local.people.dale = local.dale;
        // During the shift, operators tend Presses 1, 2, 3 synced to their press rams, plus active QC & rack patrol.
        if (isPress(phase)) {
          const pressOps = real
            ? [
                ["devon", toSpaceWorld(-11.55, -33.34, 0), "plant_floor_press_1_ram", 0.0, -1],
                ["marek", toSpaceWorld(-4.05, -33.34, 0), "plant_floor_press_2_ram", 0.34, -1],
                ["hector", toSpaceWorld(3.45, -33.34, 0), "plant_floor_press_3_ram", 0.67, -1]
              ]
            : [
                ["devon", node("plant_floor_coworker_2") ? wp("plant_floor_coworker_2").setY(0) : null, "plant_floor_press_1_ram", 0.0, -1],
                ["marek", node("plant_floor_coworker_1") ? wp("plant_floor_coworker_1").setY(0) : null, "plant_floor_press_2_ram", 0.34, 1],
                ["hector", node("plant_floor_coworker_3") ? wp("plant_floor_coworker_3").setY(0) : null, "plant_floor_press_3_ram", 0.67, 1]
              ];
          pressOps.forEach(function (c) {
            if (!c[1]) return;
            const g = figure(props, c[0], c[1], Math.PI, {
              pressTend: true,
              pressBaseYaw: Math.PI,
              pressRamNode: c[2],
              pressCycleU: c[3],
              pressStrokeParity: 0,
              ramPrevY: null,
              ramFalling: false,
              ramSynced: false,
              tubSide: c[4]
            });
            local.people[c[0]] = g;
          });
          if (real) {
            // QC inspector at plant_floor_qc_bench holding a real stamped steel bracket + handheld Vernier caliper.
            const qcAt = toSpaceWorld(15.5, -44.85, 0);
            const qc = figure(props, "qc_inspector", qcAt, Math.PI, { qcInspect: true, baseYaw: Math.PI });
            local.people.qc_inspector = qc;
            // Active material handler / rigger checking staged rack manifests cleanly on the concrete aisle side clear of the yellow stripe.
            const mhAt = toSpaceWorld(22.82, -39.38, 0);
            const mhYaw = Math.PI / 2 - 0.58;
            const mh = figure(props, "mat_handler", mhAt, mhYaw, { rackCheck: true, baseYaw: mhYaw });
            local.people.mat_handler = mh;
            // Replace Dale's static wall-staring spot under the mezzanine with an active south-rack & floor
            // inspection patrol using the calibrated walkPerson engine + clipboard rack-check pauses.
            if (local.dale) {
              local.dale.position.copy(toSpaceWorld(15.2, -19.2, 0));
              local.dale.rotation.y = 0;
              local.dale.userData.rackCheck = true;
              local.dale.userData.patrol = {
                stops: [
                  { pos: toSpaceWorld(15.2, -19.2, 0), faceYaw: 0, dwell: 3.4 },
                  { pos: toSpaceWorld(13.2, -19.2, 0), faceYaw: 0, dwell: 3.6 },
                  { pos: toSpaceWorld(10.8, -19.2, 0), faceYaw: 0, dwell: 3.2 },
                  { pos: toSpaceWorld(17.2, -21.2, 0), faceYaw: Math.PI, dwell: 2.8 }
                ],
                idx: 0,
                dwellLeft: 1.6,
                speed: 1.08
              };
            }
          }
        } else { local.running = false; local.winding = 1; }
        if (phase === "walk_out") ensureWalkoutCoworkers();
        if (phase === "all_hands") buildCrowd(props, false);
        // The player's chair across the desk from Linda: epi-plant's marker (foot level, userData.seatY), or one of ours.
        const desk = wp("plant_floor_office_desk"), linda = wp("plant_floor_linda");
        const mark = node("plant_floor_office_chair_player");
        let chairAt;
        if (mark) chairAt = wp("plant_floor_office_chair_player");
        else {
          chairAt = new THREE.Vector3(desk.x, 0, desk.z + (desk.z - linda.z) * 0.95);
          box(0.5, 0.06, 0.5, 0x2a2a2e, chairAt.x, 0.46, chairAt.z, props); box(0.5, 0.5, 0.06, 0x2a2a2e, chairAt.x, 0.72, chairAt.z + 0.25, props);
        }
        const seatY = mark && isFinite(mark.userData.seatY) ? mark.userData.seatY : 0.46;
        local.chairSeat = new THREE.Object3D(); props.add(local.chairSeat);
        local.chairSeat.position.set(chairAt.x, chairAt.y + seatY + 0.72, chairAt.z);
        // Looking at Linda: lookAt points an Object3D's +z at the target, so aim it at the point opposite her.
        local.chairSeat.lookAt(new THREE.Vector3(2 * chairAt.x - linda.x, local.chairSeat.position.y, 2 * chairAt.z - linda.z));
        const back = chairAt.clone().sub(linda).setY(0).normalize();
        const door = wp("plant_floor_office_door");
        // Doorway clear opening center sits 0.50 m toward -Z from the hinge pivot at plant_floor_office_door.
        const doorOpenCenter = real ? new THREE.Vector3(door.x, 0, door.z - 0.50) : door.clone().setY(0);
        local.chairStand = new THREE.Object3D(); props.add(local.chairStand);
        if (real) {
          // Verified 0.635 m clearance inside the office, cleanly clear of player chair & lined up with the open doorway.
          const stW = toSpaceWorld(22.85, -19.15, 0);
          local.chairStand.position.copy(stW);
        } else {
          local.chairStand.position.set(chairAt.x + back.x * 0.65 + back.z * 0.35, 0, chairAt.z + back.z * 0.65 - back.x * 0.35);
        }
        // Standing up, Roger faces cleanly through the open doorway center (never into the hinge jamb or door slab).
        local.chairStand.lookAt(new THREE.Vector3(2 * local.chairStand.position.x - doorOpenCenter.x, 0, 2 * local.chairStand.position.z - doorOpenCenter.z));
        // The severance envelope/folder: clearly legible 1995 manila HR severance packet resting visibly on top
        // of the dark desk blotter (between the nameplate and Roger's side, clear of the gray inbox tray & mug).
        const envNode = node("plant_floor_envelope");
        if (real && meshUnder(envNode)) {
          props.attach(envNode);
          envNode.scale.set(1.25, 1.8, 1.25);
          // Add a crisp 1995 manila kraft severance folder + brass clasp detail so it reads unmistakably on the blotter.
          const manila = mesh(new THREE.BoxGeometry(0.145, 0.009, 0.225), mat({ color: 0xd9b87a, roughness: 0.86 }), envNode);
          manila.name = "prologue_severance_folder";
          manila.position.set(0, 0.004, 0);
          const band = mesh(new THREE.BoxGeometry(0.147, 0.002, 0.022), mat({ color: 0x3b4858, roughness: 0.8 }), envNode);
          band.position.set(0, 0.009, 0.068);
          const clasp = mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.003, 12), mat({ color: 0xc8a44e, metalness: 0.8, roughness: 0.3 }), envNode);
          clasp.position.set(0, 0.0095, -0.072);
          local.envelope = envNode;
        } else {
          const ev = wp("plant_floor_envelope");
          local.envelope = box(0.26, 0.010, 0.16, 0xd9b87a, ev.x, ev.y, ev.z, props);
        }
        // Slide endpoints cleanly ON TOP of the dark blotter (y = 0.799 m) to Roger's side of the nameplate,
        // starting right in front of Linda's reaching right hand and gliding cleanly across the blotter to Roger.
        const toLinda = linda.clone().sub(chairAt).setY(0);
        if (toLinda.lengthSq() > 1e-4) toLinda.normalize(); else toLinda.set(1, 0, 0);
        const deskY = real ? 0.799 : local.envelope.position.y;
        const envBase = real ? toSpaceWorld(24.18, -17.78, deskY) : local.envelope.position.clone();
        local.envelopeStartPos = envBase.clone().addScaledVector(toLinda, 0.22);
        local.envelopeEndPos = envBase.clone().addScaledVector(toLinda, -0.16);
        local.envelopeStartPos.y = deskY;
        local.envelopeEndPos.y = deskY;
        local.envelopeBaseRotY = real ? 0.48 : local.envelope.rotation.y;
        local.envelope.rotation.y = local.envelopeBaseRotY;
        local.envelopeSlid = false;
        local.envelope.position.copy(local.envelopeStartPos);
        const bd = wp("plant_floor_badge_drop");
        local.badgeDesk = buildBadgeProp(props, bd, chairAt);
        local.badgeDesk.visible = false;
        local.badgeBaseY = bd.y;
        hits.plant_floor_envelope = hitAt(props, "plant_floor_envelope", 0.34, 0.12, 0.24);
        hits.plant_floor_envelope.position.copy(local.envelopeEndPos);
        hits.plant_floor_badge_drop = hitAt(props, "plant_floor_badge_drop", 0.4, 0.12, 0.3);
        // Optional non-blocking press floor micro-interactions.
        hits.plant_floor_board = hitOn(props, ["plant_floor_production_board", "plant_floor_production_board_face"], 0.10);
        hits.plant_floor_cooler = hitOn(props, "plant_floor_water_cooler", 0.14);
        hits.plant_floor_safety = hitOn(props, ["plant_floor_safety_record", "plant_floor_safety_record_text"], 0.15);
        if (!real) [[-6, -3], [6, -3], [0, 4], [9, -5]].forEach(function (p) { const l = new THREE.PointLight(0xf0f2ff, 22, 16, 2); l.position.set(conv.x + p[0], 5.0, conv.z + p[1]); props.add(l); });
        // 5:47 is before dawn; after the clock jump to 9:15 the clerestories show an overcast day.
        if (M.setDaylight) M.setDaylight(phase === "press" ? 0 : 1);
      }
    };
    function person(parent, shirt, h) {
      const g = new THREE.Group(); parent.add(g);
      mesh(new THREE.CapsuleGeometry(0.2, h - 0.75, 6, 12), mat({ color: shirt, roughness: 0.8 }), g).position.y = (h - 0.3) / 2;
      mesh(new THREE.SphereGeometry(0.115, 16, 12), mat({ color: 0xc89a7a, roughness: 0.7 }), g).position.y = h - 0.13;
      return g;
    }
    // ---------- People: crew_workers.glb figures; a capsule stands in until the file has loaded ----------
    // ctx.crew() starts the load and returns the file's root once it is ready. Standing characters (including
    // plant_manager_m for Glen) face +z; Linda keeps her seated executive pose. Extras reuse bodies in other colors.
    const CREW = {
      stan: { node: "worker_mechanic", scale: 1.04, idle: "hip_rest" },
      devon: { node: "worker_machinist_young", scale: 0.98, idle: "hip_rest" },
      marek: { node: "worker_packer", scale: 0.97, idle: "relaxed" },
      hector: { node: "worker_carpenter", scale: 1.0, idle: "clasped" },
      dale: { node: "worker_machinist", scale: 1.03, idle: "relaxed" },
      glen: { node: "plant_manager_m", scale: 1.0, idle: "exec_standing" },
      linda: { node: "investor_exec_f", scale: 1.0 },
      extra_a: { node: "worker_packer", scale: 1.01, tint: 0x4b6276, idle: "crossed" },
      extra_b: { node: "worker_machinist_young", scale: 0.97, tint: 0x7e544a, hairTint: 0x3e2a1e, idle: "hip_rest" },
      extra_c: { node: "worker_packer", scale: 0.95, tint: 0xa47c62, idle: "relaxed" },
      extra_d: { node: "worker_carpenter", scale: 0.96, tint: 0x8d524c, hairTint: 0x3b2c22, idle: "clasped" },
      extra_e: { node: "worker_machinist_young", scale: 0.98, tint: 0x4b6878, hairTint: 0x543a28, idle: "relaxed" },
      extra_f: { node: "worker_machinist_young", scale: 0.97, tint: 0x8c7056, idle: "hip_rest" },
      extra_g: { node: "worker_carpenter", scale: 1.01, tint: 0x4a5e70, idle: "crossed" },
      extra_h: { node: "worker_carpenter", scale: 1.02, tint: 0x6d7c5e, idle: "relaxed" },
      smoker: { node: "worker_carpenter", scale: 1.02, tint: 0x3b4856, idle: "relaxed" },
      lot_walker_1: { node: "worker_mechanic", scale: 0.99, tint: 0x6b7766, idle: "relaxed" },
      lot_walker_2: { node: "worker_packer", scale: 0.96, tint: 0x8a6d56, idle: "relaxed" },
      corridor_1: { node: "worker_carpenter", scale: 1.01, tint: 0x4f6478, idle: "relaxed" },
      corridor_2: { node: "worker_machinist_young", scale: 0.96, tint: 0x765c66, idle: "relaxed" },
      qc_inspector: { node: "worker_packer", scale: 0.99, tint: 0x5c6d7e, idle: "relaxed" },
      mat_handler: { node: "worker_machinist", scale: 1.01, tint: 0x6e755c, idle: "relaxed" }
    };
    // Exclude safety hi-vis vest from fabric tinting so safety vests always stay authentic high-visibility lime/silver.
    const FABRIC = /flannel|shirt|jacket|hoodie|canvas|cargo|pants|worksuit|sweater|trouser/;
    // Soft grounded contact shadow blob placed under standing/walking indoor workers so boots feel planted on VCT tiles.
    const shadowBlobTex = K.canvasTex(64, 64, function (g, w, h) {
      const gr = g.createRadialGradient(w / 2, h / 2, 2, w / 2, h / 2, w / 2);
      gr.addColorStop(0, "rgba(12,16,20,0.42)");
      gr.addColorStop(0.55, "rgba(12,16,20,0.20)");
      gr.addColorStop(1, "rgba(12,16,20,0)");
      g.fillStyle = gr; g.fillRect(0, 0, w, h);
    });
    const shadowBlobGeo = own(new THREE.CircleGeometry(0.32, 20));
    shadowBlobGeo.rotateX(-Math.PI / 2);
    const shadowBlobMat = own(new THREE.MeshBasicMaterial({
      map: shadowBlobTex, transparent: true, opacity: 0.72, depthWrite: false,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2
    }));
    // Relaxed standing idle pose presets (glTF +Z forward, +Y up, +X left; all bones rest at identity).
    // Uses YXZ Euler order on arms so Rx swings a hanging limb forward (+Z), Ry sweeps across chest, and +sgn Rz gives outward hip clearance.
    const IDLE_POSES = {
      // Arms hanging naturally at sides: forearms/wrists pronated gently so palms face inward toward thighs
      // (zero palm-forward Frankenstein hands), soft relaxed finger curl and softly tucked thumbs.
      relaxed: {
        hips: [0, 0, 0.014], spine03: [0.02, 0.02, -0.014],
        clavicle_l: [0, 0, -0.02], clavicle_r: [0, 0, 0.02],
        upperarm01_l: [-0.03, 0, -0.035], lowerarm01_l: [-0.08, -0.14, 0.01], wrist_l: [0.02, -0.16, -0.02],
        upperarm01_r: [0.02, 0, 0.035], lowerarm01_r: [-0.08, 0.14, -0.01], wrist_r: [0.02, 0.16, 0.02],
        upperleg01_l: [-0.02, 0, 0.012], lowerleg01_l: [0.04, 0, 0],
        upperleg01_r: [0.01, 0, -0.012], lowerleg01_r: [0.02, 0, 0],
        fingerCurl: 0.14,
        thumbTuck: 0.50
      },
      // Composed standing executive stance (Glen Whitlock on plant_manager_m): shoulders square, arms hanging
      // naturally at his sides with slight elbow ease and neutral wrists (zero hovering belly-claw posture).
      exec_standing: {
        hips: [0, 0, 0.010], spine03: [0.012, 0.01, -0.010],
        clavicle_l: [0, 0, -0.015], clavicle_r: [0, 0, 0.015],
        upperarm01_l: [-0.02, 0, -0.02], lowerarm01_l: [-0.08, -0.04, 0.01], wrist_l: [0, 0, 0],
        upperarm01_r: [-0.03, 0, 0.02], lowerarm01_r: [-0.10, 0.04, -0.01], wrist_r: [0, 0, 0],
        upperleg01_l: [-0.01, 0, 0.008], lowerleg01_l: [0.02, 0, 0],
        upperleg01_r: [0.01, 0, -0.008], lowerleg01_r: [0.02, 0, 0],
        fingerCurl: 0.0
      },
      // Arms folded snugly across lower chest/torso: elbows tucked close to ribs, right forearm stacked cleanly
      // above/ahead of the left forearm so the right fist rests over the left sleeve with zero forearm overlap.
      crossed: {
        hips: [0, 0, -0.012], spine03: [0.03, -0.018, 0.012],
        clavicle_l: [0, 0.05, -0.018], clavicle_r: [0, -0.05, 0.018],
        upperarm01_l: [-0.40, -0.04, -0.07], lowerarm01_l: [-1.06, -1.18, -0.10], wrist_l: [0.02, 0.42, -0.26],
        upperarm01_r: [-0.62, 0.04, 0.07], lowerarm01_r: [-1.28, 1.16, 0.10], wrist_r: [-0.04, -0.44, 0.24],
        upperleg01_l: [0.01, 0, 0.012], lowerleg01_l: [0.02, 0, 0],
        upperleg01_r: [-0.03, 0, -0.012], lowerleg01_r: [0.05, 0, 0],
        fingerCurl: 0.24,
        thumbTuck: 0.55
      },
      // Compact waiting stance with both hands resting casually on upper hips/belt line (breaks up rear-crowd clones).
      hands_on_hips: {
        hips: [0, -0.025, 0.018], spine03: [0.015, 0.022, -0.016],
        clavicle_l: [0, 0.02, -0.015], clavicle_r: [0, -0.02, 0.015],
        upperarm01_l: [0.06, 0.06, 0.24], lowerarm01_l: [-0.62, -0.64, -0.26], wrist_l: [0.04, -0.18, -0.04],
        upperarm01_r: [0.06, -0.06, -0.24], lowerarm01_r: [-0.62, 0.64, 0.26], wrist_r: [0.04, 0.18, 0.04],
        upperleg01_l: [-0.03, 0.02, 0.016], lowerleg01_l: [0.05, 0, 0],
        upperleg01_r: [0.01, -0.02, -0.016], lowerleg01_r: [0.02, 0, 0],
        fingerCurl: 0.20,
        thumbTuck: 0.55
      },
      // Relaxed asymmetrical mechanic stance: right forearm eased casually toward hip/overall pocket with palm
      // facing inward and softly curled fingers; left arm hangs naturally with palm facing inward toward thigh.
      hip_rest: {
        hips: [0, 0.02, -0.014], spine03: [0.01, -0.025, 0.014],
        clavicle_l: [0, 0, -0.02], clavicle_r: [0, 0.02, 0.015],
        upperarm01_l: [-0.02, 0, -0.03], lowerarm01_l: [-0.10, -0.24, 0.01], wrist_l: [0.02, -0.26, -0.02],
        upperarm01_r: [0.03, -0.02, 0.02], lowerarm01_r: [-0.40, 0.34, 0.02], wrist_r: [0.02, 0.24, 0.02],
        upperleg01_l: [0.01, 0, 0.012], lowerleg01_l: [0.02, 0, 0],
        upperleg01_r: [-0.03, -0.02, -0.014], lowerleg01_r: [0.05, 0, 0],
        fingerCurl: 0.14,
        thumbTuck: 0.65
      },
      // Hands resting naturally clasped at belt level: ~2.5 cm forward/vertical separation so right palm rests
      // cleanly OVER the back of the left hand/wrist with zero finger-through-finger interpenetration.
      clasped: {
        hips: [0, 0.015, -0.012], spine03: [0.02, -0.015, 0.012],
        clavicle_l: [0, 0.02, -0.015], clavicle_r: [0, -0.02, 0.015],
        upperarm01_l: [-0.05, -0.04, -0.04], lowerarm01_l: [-0.48, -0.78, 0.02], wrist_l: [0.02, -0.20, -0.04],
        upperarm01_r: [-0.23, 0.04, 0.04], lowerarm01_r: [-0.74, 0.78, -0.02], wrist_r: [0.05, 0.24, 0.04],
        upperleg01_l: [0.01, 0, 0.012], lowerleg01_l: [0.02, 0, 0],
        upperleg01_r: [-0.02, -0.02, -0.012], lowerleg01_r: [0.04, 0, 0],
        fingerCurl: 0.18,
        thumbTuck: 0.75
      },
      // Uneasy supervisor HR office stance (Dale): left arm tucked against left ribcage with forearm cradling
      // the portrait clipboard vertically and thumb wrapped cleanly over the side rail (zero waiter-tray palm-up hold).
      dale_office: {
        hips: [0, -0.02, 0.015], spine03: [0.03, 0.02, -0.015],
        clavicle_l: [0, 0.03, -0.018], clavicle_r: [0, -0.02, 0.018],
        upperarm01_l: [-0.14, -0.06, -0.06], lowerarm01_l: [-1.02, -0.34, 0.04], wrist_l: [0.04, 0.36, -0.04],
        upperarm01_r: [0.02, 0.0, 0.035], lowerarm01_r: [-0.16, 0.22, -0.01], wrist_r: [0.02, 0.24, 0.02],
        upperleg01_l: [-0.02, 0.02, 0.010], lowerleg01_l: [0.04, 0, 0],
        upperleg01_r: [0.01, -0.02, -0.010], lowerleg01_r: [0.02, 0, 0],
        fingerCurl: 0.14,
        thumbTuck: 0.55
      },
      // Walk-out quiet asymmetric stances: contrapposto hip shift, staggered feet (no rigid symmetric A-frame),
      // and natural asymmetric arm positions as coworkers watch Roger leave.
      walkout_shift_l: {
        hips: [0, 0.06, 0.038], spine03: [0.02, -0.055, -0.034],
        clavicle_l: [0, 0.01, -0.02], clavicle_r: [0, 0.03, 0.018],
        upperarm01_l: [-0.04, -0.02, -0.042], lowerarm01_l: [-0.18, -0.24, 0.01], wrist_l: [0.02, -0.24, -0.02],
        upperarm01_r: [0.06, -0.14, 0.08], lowerarm01_r: [-0.72, 0.62, 0.02], wrist_r: [0.02, 0.30, 0.04],
        upperleg01_l: [0.01, -0.03, -0.038], lowerleg01_l: [0.02, 0, 0], foot_l: [0, 0, 0],
        upperleg01_r: [-0.10, 0.09, 0.016], lowerleg01_r: [0.15, 0, 0], foot_r: [-0.04, 0.05, 0],
        fingerCurl: 0.16,
        thumbTuck: 0.60
      },
      walkout_shift_r: {
        hips: [0, -0.06, -0.038], spine03: [0.025, 0.05, 0.034],
        clavicle_l: [0, 0.04, -0.018], clavicle_r: [0, -0.04, 0.018],
        upperarm01_l: [-0.30, -0.04, -0.06], lowerarm01_l: [-0.94, -1.04, -0.08], wrist_l: [0.0, 0.36, -0.22],
        upperarm01_r: [-0.38, 0.04, 0.06], lowerarm01_r: [-1.06, 1.06, 0.08], wrist_r: [0.0, -0.36, 0.22],
        upperleg01_l: [-0.10, -0.09, -0.016], lowerleg01_l: [0.15, 0, 0], foot_l: [-0.04, -0.05, 0],
        upperleg01_r: [0.01, 0.03, 0.038], lowerleg01_r: [0.02, 0, 0], foot_r: [0, 0, 0],
        fingerCurl: 0.22,
        thumbTuck: 0.55
      }
    };
    const ARM_YXZ = { upperarm01_l: true, lowerarm01_l: true, upperarm01_r: true, lowerarm01_r: true };
    const IDLE_BONES = [
      "hips", "spine03", "spine02", "spine01", "neck01", "jaw",
      "clavicle_l", "clavicle_r",
      "upperarm01_l", "lowerarm01_l", "wrist_l",
      "upperarm01_r", "lowerarm01_r", "wrist_r",
      "upperleg01_l", "lowerleg01_l", "foot_l", "toe1_1_l",
      "upperleg01_r", "lowerleg01_r", "foot_r", "toe1_1_r"
    ];
    function tuckSideThumb(b, sd, amt) {
      const sgn = sd === "l" ? -1 : 1;
      const t = amt || 0;
      const t1 = b["finger1_1_" + sd], t2 = b["finger1_2_" + sd], t3 = b["finger1_3_" + sd];
      if (t1) t1.rotation.set(0.24 * t, -sgn * 0.14 * t, sgn * 0.12 * t);
      if (t2) t2.rotation.set(0.10 * t, 0, sgn * 0.18 * t);
      if (t3) t3.rotation.set(0.06 * t, 0, sgn * 0.14 * t);
    }
    function curlSideFingers(b, sd, amt, thumbAmt) {
      const sgn = sd === "l" ? -1 : 1;
      for (let f = 2; f <= 5; f++) {
        const w = 0.8 + (f - 2) * 0.12;
        const b1 = b["finger" + f + "_1_" + sd], b2 = b["finger" + f + "_2_" + sd], b3 = b["finger" + f + "_3_" + sd];
        if (b1) b1.rotation.set(0, 0, sgn * amt * w);
        if (b2) b2.rotation.set(0, 0, sgn * amt * w * 0.85);
        if (b3) b3.rotation.set(0, 0, sgn * amt * w * 0.45);
      }
      if (thumbAmt !== undefined) tuckSideThumb(b, sd, thumbAmt);
    }
    // Full 3-phalanx palmar grip curl for held tools/brackets/clipboards so distal phalanges wrap naturally around
    // steel flanges or clipboard side rails instead of poking straight out.
    function curlGripFingers(b, sd, amt, thumbAmt, opts) {
      const sgn = sd === "l" ? -1 : 1;
      const idxScale = (opts && isFinite(opts.indexScale)) ? opts.indexScale : 1.0;
      const idxAdduct = (opts && isFinite(opts.indexAdduct)) ? opts.indexAdduct : 0.0;
      for (let f = 2; f <= 5; f++) {
        const baseW = 0.88 + (f - 2) * 0.08;
        const w = f === 2 ? baseW * idxScale : baseW;
        const b1 = b["finger" + f + "_1_" + sd], b2 = b["finger" + f + "_2_" + sd], b3 = b["finger" + f + "_3_" + sd];
        if (b1) b1.rotation.set(f === 2 ? idxAdduct : 0, 0, sgn * amt * w);
        if (b2) b2.rotation.set(0, 0, sgn * amt * w * 0.92);
        if (b3) b3.rotation.set(0, 0, sgn * amt * w * 0.72);
      }
      if (thumbAmt !== undefined) tuckSideThumb(b, sd, thumbAmt);
    }
    // Dedicated clipboard rail grip: curls left index finger cleanly around the clipboard rail alongside middle/ring/pinky
    // while pressing the thumb pad visibly onto the front rail (eliminates rigid horizontal pointing index finger).
    function curlClipboardFingers(b, sd) {
      curlGripFingers(b, sd || "l", 0.72, 0.26, { indexScale: 1.24, indexAdduct: -0.16 });
    }
    // Natural smoker inter-finger V-pinch: index & middle extend softly around the cigarette barrel while ring & pinky
    // curl loosely into the palm and the thumb rests relaxed beside the palm (zero claw dangle, zero knuckle pierce).
    function curlSmokerFingers(b, raise) {
      const r = BIOMECH.clamp(raise || 0, 0, 1);
      const pinch = 0.20 + r * 0.06;
      if (b.finger2_1_r) b.finger2_1_r.rotation.set(0.05, 0, pinch);
      if (b.finger2_2_r) b.finger2_2_r.rotation.set(0, 0, pinch * 0.92);
      if (b.finger2_3_r) b.finger2_3_r.rotation.set(0, 0, pinch * 0.62);
      if (b.finger3_1_r) b.finger3_1_r.rotation.set(-0.05, 0, pinch * 1.15);
      if (b.finger3_2_r) b.finger3_2_r.rotation.set(0, 0, pinch * 1.02);
      if (b.finger3_3_r) b.finger3_3_r.rotation.set(0, 0, pinch * 0.70);
      for (let f = 4; f <= 5; f++) {
        const w = 0.82 + (f - 4) * 0.14;
        const b1 = b["finger" + f + "_1_r"], b2 = b["finger" + f + "_2_r"], b3 = b["finger" + f + "_3_r"];
        if (b1) b1.rotation.set(0, 0, 0.80 * w);
        if (b2) b2.rotation.set(0, 0, 0.76 * w);
        if (b3) b3.rotation.set(0, 0, 0.52 * w);
      }
      tuckSideThumb(b, "r", 0.42 + r * 0.08);
    }
    function curlFingers(b, amt, thumbAmt) {
      curlSideFingers(b, "l", amt, thumbAmt);
      curlSideFingers(b, "r", amt, thumbAmt);
    }
    function curlLindaDeskFingers(b) {
      ["l", "r"].forEach(function (sd) {
        const sgn = sd === "l" ? 1 : -1;
        const topHand = sd === "l";
        for (let f = 2; f <= 5; f++) {
          const w = 0.88 + (f - 2) * 0.09;
          const b1 = b["finger" + f + "_1_" + sd], b2 = b["finger" + f + "_2_" + sd], b3 = b["finger" + f + "_3_" + sd];
          if (b1) b1.rotation.set((topHand ? 0.22 : 0.14) * w, 0, sgn * (topHand ? 0.14 : 0.10) * w);
          if (b2) b2.rotation.set((topHand ? 0.28 : 0.18) * w, 0, sgn * (topHand ? 0.16 : 0.12) * w);
          if (b3) b3.rotation.set((topHand ? 0.16 : 0.10) * w, 0, sgn * (topHand ? 0.10 : 0.08) * w);
        }
        const t1 = b["finger1_1_" + sd], t2 = b["finger1_2_" + sd];
        if (t1) t1.rotation.set(topHand ? 0.14 : 0.10, 0, sgn * 0.10);
        if (t2) t2.rotation.set(topHand ? 0.12 : 0.08, 0, sgn * 0.08);
      });
    }
    // Upright standing posture compensation: keeps worker_carpenter (Hector) spine strictly neutral (0.00-0.03 rad)
    // while pulling his baked backward-slanted MPFB2 thighs plumb beneath his hips (with matching flat-foot ankle offset).
    function uprightPostureFix(def) {
      if (def && def.node === "worker_carpenter") {
        return { spine03X: 0.0, spine02X: 0.0, thighX: -0.115, kneeX: 0.0, footX: 0.115, armX: 0.0 };
      }
      return null;
    }
    function applyIdlePose(g) {
      const b = g.userData.bones;
      if (!b) return;
      const def = CREW[g.userData.who];
      if (!def || def.stand || g.userData.who === "linda" || g.userData.seatY !== undefined) return;
      const preset = IDLE_POSES[g.userData.idlePose || def.idle || "relaxed"] || IDLE_POSES.relaxed;
      for (let i = 0; i < IDLE_BONES.length; i++) {
        const k = IDLE_BONES[i], bn = b[k];
        if (!bn) continue;
        if (ARM_YXZ[k]) bn.rotation.order = "YXZ";
        const r = preset[k];
        if (r) bn.rotation.set(r[0], r[1], r[2]);
        else bn.rotation.set(0, 0, 0);
      }
      const pfix = uprightPostureFix(def);
      if (pfix) {
        if (b.spine03) b.spine03.rotation.x += pfix.spine03X;
        if (b.spine02) b.spine02.rotation.x += pfix.spine02X;
        ["l", "r"].forEach(function (sd) {
          if (b["upperleg01_" + sd]) b["upperleg01_" + sd].rotation.x += pfix.thighX;
          if (b["lowerleg01_" + sd]) b["lowerleg01_" + sd].rotation.x += pfix.kneeX;
          if (b["foot_" + sd]) b["foot_" + sd].rotation.x += pfix.footX;
          if (b["upperarm01_" + sd]) b["upperarm01_" + sd].rotation.x += pfix.armX;
        });
      } else if (g.userData.walkCalib && g.userData.walkCalib.l && g.userData.walkCalib.l.thighRestPitch > 0.10) {
        // Gently plumb standing MPFB2 legs beneath hips so indoor coworkers do not exhibit backward leg slant.
        const plumb = -Math.min(0.085, (g.userData.walkCalib.l.thighRestPitch - 0.05) * 0.65);
        ["l", "r"].forEach(function (sd) {
          if (b["upperleg01_" + sd]) b["upperleg01_" + sd].rotation.x += plumb;
          if (b["foot_" + sd]) b["foot_" + sd].rotation.x -= plumb;
        });
      }
      if (b.hips && g.userData.hipsRestPos) b.hips.position.copy(g.userData.hipsRestPos);
      curlFingers(b, preset.fingerCurl !== undefined ? preset.fingerCurl : 0.0, preset.thumbTuck || 0.0);
      if (g.userData.clipboard) {
        // Secure side-rail clipboard grip: left index through pinky curl cleanly around masonite rail/backing.
        curlClipboardFingers(b, "l");
      }
      g.userData.idleBase = preset;
      g.userData.postureFix = pfix;
    }
    // Parameterized 1995 Halvorsen Stamping clipboard paper generator (Shift 1 Roster for Dale, Rack Manifest for Rigger).
    function makeClipboardPaperTex(spec) {
      const tex = K.canvasTex(256, 340, function (g, w, h) {
        g.fillStyle = "#f2eee2"; g.fillRect(0, 0, w, h);
        g.fillStyle = spec.bannerBg || "#23303d"; g.fillRect(16, 18, w - 32, 24);
        g.fillStyle = "#f2eee2"; g.font = "bold 11px sans-serif"; g.textAlign = "center";
        g.fillText(spec.header, w / 2, 34);
        g.fillStyle = "#2a3036"; g.font = "bold 10px monospace"; g.textAlign = "left";
        g.fillText(spec.subheader, 18, 58);
        g.strokeStyle = "#8a94a0"; g.lineWidth = 1.5;
        g.beginPath(); g.moveTo(16, 66); g.lineTo(w - 16, 66); g.stroke();
        const rows = spec.rows || [];
        g.font = "10.5px monospace";
        for (let i = 0; i < rows.length; i++) {
          const y = 88 + i * 28;
          g.strokeStyle = "#c8c4b8"; g.lineWidth = 1;
          g.beginPath(); g.moveTo(16, y + 8); g.lineTo(w - 16, y + 8); g.stroke();
          g.fillStyle = "#22262b"; g.fillText(rows[i], 20, y);
          g.strokeStyle = "#48525c"; g.strokeRect(w - 42, y - 10, 12, 12);
          if (i < (spec.checkedCount || 0)) {
            g.strokeStyle = i === spec.redIndex ? "#9e2a24" : "#22466e"; g.lineWidth = 2;
            g.beginPath(); g.moveTo(w - 40, y - 4); g.lineTo(w - 36, y); g.lineTo(w - 31, y - 9); g.stroke();
          }
        }
      });
      tex.anisotropy = 4;
      return tex;
    }
    const clipboardPaperTex = makeClipboardPaperTex({
      header: "HALVORSEN STAMPING - SHIFT 1",
      subheader: "LINE 4 ROSTER   10/17/95",
      rows: ["H. RUIZ", "M. NOWAK", "S. DOMBROWSKI", "D. PRICE", "R. HALVORSEN", "K. MEYER", "B. KOWALSKI", "T. NGUYEN"],
      checkedCount: 5,
      redIndex: 4
    });
    const riggerManifestTex = makeClipboardPaperTex({
      bannerBg: "#2e3b30",
      header: "HALVORSEN - RACK MANIFEST",
      subheader: "BAY E STAGING   10/17/95",
      rows: ["E-01 BKT-160  250", "E-02 BKT-160  250", "E-03 DIE-LUBE  4D", "E-04 COIL 14GA 2R", "E-05 BKT-160  180", "E-06 SCRAP    CLR", "E-07 PALLET   OK", "E-08 LINE 4  HOLD"],
      checkedCount: 6,
      redIndex: 5
    });
    function attachClipboard(wrist, opts) {
      const cb = new THREE.Group();
      cb.name = "prologue_clipboard";
      const isRigger = !!(opts && opts.rigger);
      // Closed-form portrait side-rail grip: white printed sheet + top matte steel clip face cleanly clear of hi-vis
      // vests while left fingers curl securely behind the masonite rail and thumb rests along the front edge.
      if (opts && opts.cradled) {
        cb.position.set(-0.111, -0.086, 0.093);
        cb.rotation.set(-1.897, 1.112, 2.586);
      } else if (isRigger) {
        // Printed rack manifest sheet + steel clip face UPWARD toward the rigger's eyes (dotPaperToHead ~ 0.97)
        // while cradled cleanly in his left supporting grip with zero thumb pass-through.
        cb.position.set(-0.082, -0.140, 0.068);
        cb.rotation.set(1.522, -0.920, -0.288);
      } else {
        cb.position.set(-0.107, -0.082, 0.089);
        cb.rotation.set(-1.897, 1.112, 2.586);
      }
      // Portrait masonite clipboard backing (0.007 m thick along X, 0.30 m tall along +Y, 0.22 m wide along Z).
      mesh(new THREE.BoxGeometry(0.007, 0.30, 0.22), mat({ color: 0x6e4e30, roughness: 0.84 }), cb);
      // Crisp portrait off-white printed paper sheet resting cleanly on the outward reading (-X) face.
      const paperTex = isRigger ? riggerManifestTex : clipboardPaperTex;
      const sheet = mesh(new THREE.BoxGeometry(0.003, 0.264, 0.194), mat({ color: 0xffffff, map: paperTex, roughness: 0.90 }), cb);
      sheet.position.set(-0.0052, -0.008, 0);
      // Matte-satin brushed steel spring clip centered cleanly at the TOP edge (+Y); higher roughness prevents ceiling bloom glare.
      const clipSteel = mat({ color: 0x767f88, metalness: 0.42, roughness: 0.62 });
      const clipBase = mesh(new THREE.BoxGeometry(0.006, 0.026, 0.082), clipSteel, cb);
      clipBase.position.set(-0.0085, 0.132, 0);
      const clipBar = mesh(new THREE.BoxGeometry(0.011, 0.012, 0.064), clipSteel, cb);
      clipBar.position.set(-0.0135, 0.123, 0);
      const clipBail = mesh(new THREE.BoxGeometry(0.005, 0.022, 0.042), clipSteel, cb);
      clipBail.position.set(-0.0165, 0.138, 0);
      clipBail.rotation.z = -0.28;
      wrist.add(cb);
      return cb;
    }
    function attachCaliper(wrist) {
      const cal = new THREE.Group();
      cal.name = "prologue_vernier_caliper";
      // Seated cleanly inside the right thumb-and-index grip pad clear of the sleeve cuff, with the mechanical dial
      // facing the inspector/camera and the measuring jaws reaching inward toward the left-hand L-bracket.
      cal.position.set(0.026, -0.136, 0.044);
      cal.rotation.set(0.42, -0.34, -0.24);
      const steelMat = mat({ color: 0xd4dbe2, metalness: 0.86, roughness: 0.22 });
      const sliderMat = mat({ color: 0x8e98a4, metalness: 0.78, roughness: 0.30 });
      const dialMat = mat({ color: 0xf4f1e6, roughness: 0.45, metalness: 0.1 });
      // Main graduated scale beam (210 mm long).
      mesh(new THREE.BoxGeometry(0.21, 0.016, 0.005), steelMat, cal);
      // Fixed measuring jaw at inward (+X) end pointing cleanly toward the L-bracket.
      const jawL = mesh(new THREE.BoxGeometry(0.014, 0.058, 0.0055), steelMat, cal);
      jawL.position.set(0.098, -0.022, 0);
      // Inside-measurement upper nib at inward end.
      const nibL = mesh(new THREE.BoxGeometry(0.010, 0.022, 0.0045), steelMat, cal);
      nibL.position.set(0.098, 0.018, 0);
      // Sliding carriage + movable jaw positioned cleanly around a bracket flange width.
      const carriage = mesh(new THREE.BoxGeometry(0.048, 0.026, 0.011), sliderMat, cal);
      carriage.position.set(0.016, 0, 0.001);
      const jawR = mesh(new THREE.BoxGeometry(0.014, 0.058, 0.0055), steelMat, cal);
      jawR.position.set(0.034, -0.022, 0);
      const nibR = mesh(new THREE.BoxGeometry(0.010, 0.022, 0.0045), steelMat, cal);
      nibR.position.set(0.034, 0.018, 0);
      // Classic 1990s mechanical dial bezel on the Vernier carriage facing the viewer.
      const dialRim = mesh(new THREE.CylinderGeometry(0.017, 0.017, 0.008, 16), sliderMat, cal);
      dialRim.rotation.x = Math.PI / 2;
      dialRim.position.set(0.004, -0.002, 0.007);
      const dialFace = mesh(new THREE.CircleGeometry(0.014, 16), dialMat, cal);
      dialFace.position.set(0.004, -0.002, 0.0115);
      wrist.add(cal);
      return cal;
    }
    function buildCoffeeCupMesh() {
      const cup = new THREE.Group();
      cup.name = "prologue_coffee_cup";
      const body = mesh(new THREE.CylinderGeometry(0.039, 0.031, 0.112, 14), mat({ color: 0xeae5d9, roughness: 0.85 }), cup);
      body.position.y = 0.056;
      const sleeve = mesh(new THREE.CylinderGeometry(0.0375, 0.0345, 0.044, 14), mat({ color: 0x9b7a56, roughness: 0.92 }), cup);
      sleeve.position.y = 0.054;
      const lid = mesh(new THREE.CylinderGeometry(0.0415, 0.0415, 0.012, 14), mat({ color: 0x222528, roughness: 0.55 }), cup);
      lid.position.y = 0.116;
      return cup;
    }
    function attachCoffeeCup(wrist) {
      const cup = buildCoffeeCupMesh();
      // Seat cup cleanly in front of the palmar wrap (+X palmar, -Y distal) so curled fingers embrace the sleeve with zero knuckle clip.
      cup.position.set(0.058, -0.118, -0.022);
      cup.rotation.set(1.24, 0.0, 0.06);
      wrist.add(cup);
      return cup;
    }
    const NPC_RADIUS = 0.26;
    const people = []; // every figure in the current space
    const npcColliders = [];
    const tmpNpcPos = new THREE.Vector3();
    function isShownObj(o) { for (let x = o; x; x = x.parent) if (!x.visible) return false; return true; }
    // Live capsule colliders for all visible NPCs in the active space (fed to fp_controls.js).
    function getPeopleColliders() {
      npcColliders.length = 0;
      if (!space) return npcColliders;
      for (let i = 0; i < people.length; i++) {
        const g = people[i];
        if (!g || !g.parent || !isShownObj(g)) continue;
        g.getWorldPosition(tmpNpcPos);
        npcColliders.push({
          x: tmpNpcPos.x,
          z: tmpNpcPos.z,
          radius: NPC_RADIUS,
          moving: !!g.userData.walking,
          dirX: g.userData.dirX || 0,
          dirZ: g.userData.dirZ || 0
        });
      }
      if (local.linda && people.indexOf(local.linda) === -1 && local.linda.parent && isShownObj(local.linda)) {
        local.linda.getWorldPosition(tmpNpcPos);
        npcColliders.push({ x: tmpNpcPos.x, z: tmpNpcPos.z, radius: NPC_RADIUS, moving: false, dirX: 0, dirZ: 0 });
      }
      return npcColliders;
    }
    const crewRoot = function () { return ctx.crew ? ctx.crew() : null; };
    function figure(parent, who, at, yaw, initData) {
      const g = new THREE.Group(); g.name = "prologue_" + who; parent.add(g);
      g.position.copy(at); g.rotation.y = yaw || 0;
      g.userData.who = who; g.userData.headYaw = 0; g.userData.headPitch = 0;
      g.userData.idleSeed = BIOMECH.hashSeed(who, people.length);
      if (initData) Object.assign(g.userData, initData);
      // Grounded contact shadow disc for standing/walking workers (keeps boots visually planted on VCT floor tiles).
      if (who !== "linda") {
        const sb = new THREE.Mesh(shadowBlobGeo, shadowBlobMat);
        sb.name = "prologue_shadow_blob";
        sb.position.y = 0.004;
        sb.renderOrder = 1;
        g.add(sb);
        g.userData.shadowBlob = sb;
      }
      people.push(g);
      if (!dress(g)) g.userData.stub = person(g, 0x3a4a5a, 1.76);
      return g;
    }
    // A skinned clone with its own skeleton (Object3D.clone would keep the template's bones).
    function cloneSkinned(src) {
      const clone = src.clone(true), map = new Map(), pairs = [];
      (function walk(a, b) {
        if (a.isBone) map.set(a, b);
        if (a.isSkinnedMesh) pairs.push([a, b]);
        for (let i = 0; i < Math.min(a.children.length, b.children.length); i++) walk(a.children[i], b.children[i]);
      })(src, clone);
      pairs.forEach(function (pr) {
        const sk = pr[0].skeleton; if (!sk) return;
        pr[1].bind(own(new THREE.Skeleton(sk.bones.map(function (b) { return map.get(b) || b; }), sk.boneInverses.map(function (m) { return m.clone(); }))), pr[0].bindMatrix);
      });
      return clone;
    }
    // Puts the figure's body in once the file has loaded; false until then.
    function dress(g) {
      if (g.userData.body) return true;
      const def = CREW[g.userData.who], root = crewRoot(), src = root && def ? root.getObjectByName(def.node) : null;
      if (!src) return false;
      if (g.userData.stub) { g.remove(g.userData.stub); g.userData.stub = null; }
      const body = cloneSkinned(src), bones = {};
      body.scale.setScalar(def.scale || 1);
      body.traverse(function (o) {
        // GLTFLoader suffixes repeated names (upperleg01_l_3): every body has the same bone names.
        if (o.isBone) { const k = o.name.replace(/_\d+$/, ""); if (!bones[k]) bones[k] = o; }
        if (!o.isMesh) return;
        o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false;
        const tint = function (m) {
          if (!m || !m.color) return m;
          const nm = m.name || "";
          if (def.tint && FABRIC.test(nm)) {
            const c = own(m.clone()); c.color.multiply(new THREE.Color(def.tint)); return c;
          }
          if (def.hairTint && /hair_card/.test(nm)) {
            const c = own(m.clone()); c.color.multiply(new THREE.Color(def.hairTint)); return c;
          }
          return m;
        };
        if (def.tint || def.hairTint) o.material = Array.isArray(o.material) ? o.material.map(tint) : tint(o.material);
      });
      g.add(body); g.userData.body = body; g.userData.bones = bones;
      if (bones.hips) g.userData.hipsRestPos = bones.hips.position.clone();
      if (bones.eye_l) g.userData.eyeRestL = bones.eye_l.quaternion.clone();
      if (bones.eye_r) g.userData.eyeRestR = bones.eye_r.quaternion.clone();
      if (g.userData.idleSeed === undefined) g.userData.idleSeed = BIOMECH.hashSeed(g.userData.who, people.indexOf(g));
      // Measure exact per-side bind-pose leg & arm geometry before any idle pose modifies bone rotations.
      g.userData.walkCalib = BIOMECH.calibrateSkeleton(g, THREE);
      // Subtle per-archetype / per-worker walking cadence & posture variety so coworkers do not march in lockstep.
      const sdWalk = g.userData.idleSeed || 1.0;
      const archNode = def ? def.node : "";
      const archStride = archNode === "worker_packer" ? 0.96 : archNode === "worker_machinist_young" ? 1.03 : archNode === "worker_carpenter" ? 0.97 : 1.0;
      const archArm = archNode === "worker_packer" ? 0.92 : archNode === "worker_machinist_young" ? 1.06 : 1.0;
      const archLean = archNode === "worker_packer" ? 0.008 : archNode === "worker_machinist" ? 0.004 : 0.0;
      g.userData.walkStyle = {
        strideScale: BIOMECH.clamp(archStride + ((sdWalk * 0.71) % 0.05) - 0.025, 0.93, 1.06),
        armScale: BIOMECH.clamp(archArm + ((sdWalk * 1.13) % 0.12) - 0.06, 0.86, 1.12),
        leanBias: archLean
      };
      if (def.stand) standUp(g);
      else if (g.userData.seatY !== undefined) sitDown(g);
      else if (g.userData.who === "linda") {
        // Linda Marsh office desk rest pose: left hand elevated cleanly OVER her right wrist/dorsum while her right
        // hand rests composed on the desk blotter (zero finger-through-knuckle interpenetration, clear of coffee mug).
        const lindaDeskBase = {
          upperarm01_l: [-0.09, -0.06, 0.05], lowerarm01_l: [-0.07, -0.10, 0.02], wrist_l: [-0.10, -0.08, 0.04],
          upperarm01_r: [0.02, 0.02, -0.02], lowerarm01_r: [0.02, 0.05, 0], wrist_r: [-0.12, 0.05, -0.05]
        };
        ["l", "r"].forEach(function (sd) {
          const ua = bones["upperarm01_" + sd], la = bones["lowerarm01_" + sd], wr = bones["wrist_" + sd];
          if (ua) { ua.rotation.order = "YXZ"; ua.rotation.set.apply(ua.rotation, lindaDeskBase["upperarm01_" + sd]); }
          if (la) { la.rotation.order = "YXZ"; la.rotation.set.apply(la.rotation, lindaDeskBase["lowerarm01_" + sd]); }
          if (wr) wr.rotation.set.apply(wr.rotation, lindaDeskBase["wrist_" + sd]);
        });
        curlLindaDeskFingers(bones);
        g.userData.lindaDeskBase = lindaDeskBase;
      }
      else applyIdlePose(g);
      if (g.userData.isSmoker && bones.wrist_r) {
        // Seat cigarette origin squarely between the distal phalanges of right index (finger2) and middle (finger3)
        // in the palmar/inter-finger space (+X palmar, -Y distal), with filter inward toward palm/lips and glowing
        // ember pointing cleanly outward away from face and knuckles (zero dorsal knuckle piercing).
        const cig = new THREE.Group(); cig.name = "prologue_cigarette";
        cig.position.set(0.017, -0.140, 0.012);
        cig.rotation.set(0.0, 0.22, 1.68);
        const filter = mesh(new THREE.CylinderGeometry(0.0040, 0.0040, 0.022, 8), mat({ color: 0xc98a4a, roughness: 0.85 }), cig);
        filter.position.y = -0.011; filter.castShadow = false;
        const paper = mesh(new THREE.CylinderGeometry(0.0040, 0.0040, 0.056, 8), mat({ color: 0xefede8, roughness: 0.9 }), cig);
        paper.position.y = 0.028; paper.castShadow = false;
        const emberMat = own(new THREE.MeshBasicMaterial({ color: 0xff6e18, toneMapped: false }));
        const ember = new THREE.Mesh(own(new THREE.SphereGeometry(0.0056, 10, 10)), emberMat);
        ember.position.y = 0.058;
        cig.add(ember);
        const emberLight = new THREE.PointLight(0xff6618, 0.36, 1.25, 2);
        emberLight.position.set(0, 0.066, 0);
        cig.add(emberLight);
        bones.wrist_r.add(cig);
        curlSmokerFingers(bones, 0);
        g.userData.cig = cig;
        g.userData.cigEmber = ember;
        g.userData.cigEmberMat = emberMat;
        g.userData.cigLight = emberLight;
      }
      if (g.userData.pressTend && bones.wrist_r) {
        // Seat stamped steel L-bracket down inside right palmar thumb-and-index pinch pocket (+X palmar, -Y distal)
        // with the flat base flange cradled inside the curled fingers and right thumb pad squarely on solid steel clear of the punched hole.
        const hb = mesh(bracketGeo.clone(), bracketMat, bones.wrist_r);
        hb.name = "prologue_press_bracket";
        hb.scale.setScalar(0.92);
        hb.position.set(0.048, -0.141, 0.021);
        hb.rotation.set(0.10, 0.14, 1.48);
        hb.visible = false;
        g.userData.handBracket = hb;
      }
      if (g.userData.qcInspect) {
        if (bones.wrist_l) {
          // Mount stamped steel L-bracket cleanly along left fingertips & palm outward (-X / +Z) clear of the left
          // thumb-index web and thumb tip so steel NEVER clips skin while staying aligned with the right-hand vernier caliper.
          const qcB = mesh(bracketGeo.clone(), bracketMat, bones.wrist_l);
          qcB.name = "prologue_qc_bracket";
          qcB.scale.setScalar(0.94);
          qcB.position.set(-0.088, -0.130, 0.088);
          qcB.rotation.set(0.10, 0.24, 0.12);
          qcB.visible = true;
          g.userData.handBracket = qcB;
        }
        if (bones.wrist_r) {
          g.userData.caliper = attachCaliper(bones.wrist_r);
        }
        curlGripFingers(bones, "l", 0.50, 0.14);
        curlSideFingers(bones, "r", 0.54, 0.66);
      }
      if ((g.userData.rackCheck || g.userData.holdsClipboard) && bones.wrist_l && !g.userData.clipboard) {
        g.userData.clipboard = attachClipboard(bones.wrist_l, { cradled: g.userData.idlePose === "dale_office", rigger: g.userData.who === "mat_handler" });
        curlClipboardFingers(bones, "l");
        if (g.userData.who === "mat_handler") {
          tuckSideThumb(bones, "l", 0.78);
          curlSideFingers(bones, "r", 0.44, 0.82);
        }
      }
      if (g.userData.holdsCoffee && !g.userData.coffeeCup) {
        if (g.userData.seatedAtTable && g.parent) {
          // Ground seated Break Room coffee cup flush on the 0.750 m North laminate tabletop right beside extra_f's right hand (zero knuckle clip).
          const cup = buildCoffeeCupMesh();
          const tableSpot = space && space.real ? toSpaceWorld(-5.29, -9.32, 0.750) : g.position.clone().add(new THREE.Vector3(-0.26, 0.750, 0.70));
          cup.position.copy(tableSpot);
          g.parent.add(cup);
          g.userData.coffeeCup = cup;
          g.userData.coffeeGrounded = true;
        } else if (bones.wrist_r) {
          g.userData.coffeeCup = attachCoffeeCup(bones.wrist_r);
          curlGripFingers(bones, "r", 0.78, 0.72);
        }
      }
      return true;
    }
    // Restores a bench-seated worker back to standing height before walking out.
    function standUpFromBench(g) {
      if (g.userData.seatY === undefined) return;
      g.userData.seatY = undefined;
      g.userData.seatedBase = null;
      if (g.userData.body) g.userData.body.position.y = 0;
      applyIdlePose(g);
    }
    // A standing body sat down cleanly on a bench or Break Room chair (seat height seatY): thighs forward,
    // feet planted flat on floor, relaxed elbows resting on thighs (bench) or cleanly above table top (break table).
    function sitDown(g) {
      const b = g.userData.bones;
      if (!b || !b.upperleg01_l || !g.userData.body) return;
      g.userData.body.position.y = 0;
      if (b.hips && g.userData.hipsRestPos) b.hips.position.copy(g.userData.hipsRestPos);
      const atTable = !!g.userData.seatedAtTable;
      const whoSeated = g.userData.who || "";
      const seatBase = atTable
        ? {
            spine03: [0.08, 0, 0],
            // Table-seated Break Room posture: forearms lowered gently so palms and fingerpads rest naturally in contact
            // with the 0.750 m laminate tabletop with zero hover, and extra_f's left hand sits cleanly clear of North table props.
            upperarm01_l: whoSeated === "extra_f" ? [-0.52, 0.12, 0.06] : (whoSeated === "extra_h" ? [-0.46, -0.10, -0.04] : [-0.49, -0.10, -0.04]),
            lowerarm01_l: whoSeated === "extra_f" ? [-0.86, 0.06, 0.02] : (whoSeated === "extra_h" ? [-0.75, -0.40, 0.02] : [-0.80, -0.44, 0.02]),
            wrist_l:      whoSeated === "extra_f" ? [-0.18, -0.16, -0.02] : (whoSeated === "extra_h" ? [-0.14, -0.34, -0.02] : [-0.10, -0.34, -0.02]),
            upperarm01_r: whoSeated === "extra_f" ? [-0.46, 0.04, 0.00] : (whoSeated === "extra_h" ? [-0.61, 0.10, 0.04] : [-0.42, 0.10, 0.04]),
            lowerarm01_r: whoSeated === "extra_f" ? [-0.80, 0.18, -0.02] : (whoSeated === "extra_h" ? [-0.69, 0.41, -0.02] : [-0.82, 0.42, -0.02]),
            wrist_r:      whoSeated === "extra_f" ? [-0.14, 0.24, 0.02] : (whoSeated === "extra_h" ? [-0.20, 0.34, 0.02] : [-0.08, 0.32, 0.02])
          }
        : {
            spine03: [0.10, 0, 0],
            // Both seated forearms/wrists raised slightly above thighs and pronated cleanly so hands rest palm-down
            // softly ON TOP of his thighs (zero thigh clipping, zero stiff horizontal thumb twig).
            upperarm01_l: [-0.36, -0.08, 0.02], lowerarm01_l: [-0.74, -0.32, 0.02], wrist_l: [-0.04, -0.58, -0.04],
            upperarm01_r: [-0.36, 0.08, -0.02], lowerarm01_r: [-0.72, 0.32, -0.02], wrist_r: [-0.04, 0.58, 0.04]
          };
      ["l", "r"].forEach(function (sd) {
        const sgn = sd === "l" ? 1 : -1;
        if (b["upperleg01_" + sd]) b["upperleg01_" + sd].rotation.set(-1.46, sgn * 0.04, sgn * 0.06);
        if (b["lowerleg01_" + sd]) b["lowerleg01_" + sd].rotation.set(1.46, 0, 0);
        if (b["foot_" + sd]) b["foot_" + sd].rotation.set(0, 0, 0);
        if (b["toe1_1_" + sd]) b["toe1_1_" + sd].rotation.set(0, 0, 0);
        const ua = b["upperarm01_" + sd], la = b["lowerarm01_" + sd], wr = b["wrist_" + sd];
        if (ua) { ua.rotation.order = "YXZ"; ua.rotation.set.apply(ua.rotation, seatBase["upperarm01_" + sd]); }
        if (la) { la.rotation.order = "YXZ"; la.rotation.set.apply(la.rotation, seatBase["lowerarm01_" + sd]); }
        if (wr) wr.rotation.set.apply(wr.rotation, seatBase["wrist_" + sd]);
      });
      if (b.spine03) b.spine03.rotation.set(seatBase.spine03[0], 0, 0);
      curlFingers(b, atTable ? (whoSeated === "extra_h" ? 0.18 : 0.10) : 0.15, atTable ? 0.56 : 0.70);
      g.updateMatrixWorld(true);
      const hip = b.upperleg01_l.getWorldPosition(new THREE.Vector3()), o = g.getWorldPosition(new THREE.Vector3());
      g.userData.body.position.y = o.y + g.userData.seatY + 0.095 - hip.y;
      // Ensure BOTH boots sit cleanly grounded on the VCT floor without bench-slat clipping or hovering.
      if (b.foot_l) {
        g.updateMatrixWorld(true);
        const fL = b.foot_l.getWorldPosition(new THREE.Vector3());
        const fR = b.foot_r ? b.foot_r.getWorldPosition(new THREE.Vector3()) : fL;
        const footRestY = (g.userData.walkCalib && g.userData.walkCalib.l && g.userData.walkCalib.l.footRestY) || 0.078;
        const footErr = (o.y + footRestY) - Math.min(fL.y, fR.y);
        if (Math.abs(footErr) > 0.008 && Math.abs(footErr) < 0.16) {
          g.userData.body.position.y += footErr * 0.85;
        }
      }
      // Guarantee seated-at-table elbows and wrists clear the 0.75 m tabletop surface for every archetype height.
      if (atTable && b.lowerarm01_l && b.wrist_l) {
        const tmpArm = new THREE.Vector3();
        for (let iter = 0; iter < 3; iter++) {
          g.updateMatrixWorld(true);
          const elY = Math.min(
            b.lowerarm01_l.getWorldPosition(tmpArm).y,
            b.lowerarm01_r ? b.lowerarm01_r.getWorldPosition(tmpArm).y : 9
          );
          const wrY = Math.min(
            b.wrist_l.getWorldPosition(tmpArm).y,
            b.wrist_r ? b.wrist_r.getWorldPosition(tmpArm).y : 9
          );
          if (elY >= 0.790 && wrY >= 0.775) break;
          const lift = Math.max(0.790 - elY, 0.775 - wrY) * 2.4;
          seatBase.upperarm01_l[0] -= lift;
          seatBase.upperarm01_r[0] -= lift;
          seatBase.lowerarm01_l[0] += lift * 0.55;
          seatBase.lowerarm01_r[0] += lift * 0.55;
          b.upperarm01_l.rotation.x = seatBase.upperarm01_l[0];
          if (b.upperarm01_r) b.upperarm01_r.rotation.x = seatBase.upperarm01_r[0];
          b.lowerarm01_l.rotation.x = seatBase.lowerarm01_l[0];
          if (b.lowerarm01_r) b.lowerarm01_r.rotation.x = seatBase.lowerarm01_r[0];
        }
      }
      g.userData.seatedBase = seatBase;
    }
    // The seated executive body stood up (Glen): thighs swing down into a natural shoulder-width stance (~0.23 m
    // between ankles, zero wide A-frame splay), shins plumb vertical, feet flat with subtle natural toe-out, and
    // relaxed asymmetric executive forearms with zero wrist twist so cuffs never clip.
    function standUp(g) {
      const b = g.userData.bones;
      if (!b || !g.userData.body) return;
      g.userData.body.position.y = 0;
      ["l", "r"].forEach(function (sd) {
        const sgn = sd === "l" ? 1 : -1;
        if (b["upperleg01_" + sd]) b["upperleg01_" + sd].rotation.set(1.35, -sgn * 0.05, 0);
        if (b["lowerleg01_" + sd]) b["lowerleg01_" + sd].rotation.set(-1.34, sgn * 0.025, 0);
        if (b["foot_" + sd]) b["foot_" + sd].rotation.set(-0.01, sgn * 0.28, 0);
      });
      const execBase = {
        spine03: [0.01, 0, 0],
        clavicle_l: [0, 0, -0.015], clavicle_r: [0, 0, 0.015],
        upperarm01_l: [0.02, 0.44, 0.03], lowerarm01_l: [0.0, 0.46, -0.01], wrist_l: [0.0, 0.0, 0.0],
        upperarm01_r: [-0.07, -0.46, -0.04], lowerarm01_r: [0.0, -0.44, 0.03], wrist_r: [0.0, 0.0, 0.0]
      };
      ["l", "r"].forEach(function (sd) {
        const ua = b["upperarm01_" + sd], la = b["lowerarm01_" + sd], wr = b["wrist_" + sd];
        if (ua) { ua.rotation.order = "YXZ"; ua.rotation.set.apply(ua.rotation, execBase["upperarm01_" + sd]); }
        if (la) { la.rotation.order = "YXZ"; la.rotation.set.apply(la.rotation, execBase["lowerarm01_" + sd]); }
        if (wr) wr.rotation.set.apply(wr.rotation, execBase["wrist_" + sd]);
      });
      curlFingers(b, -0.05);
      g.userData.execBase = execBase;
      if (!b.foot_l) return;
      g.updateMatrixWorld(true);
      const f = b.foot_l.getWorldPosition(new THREE.Vector3()), o = g.getWorldPosition(new THREE.Vector3());
      g.userData.body.position.y = o.y + 0.08 - f.y;
    }
    // Distance-locked biomechanical walk pose driven by BIOMECH.computeWalkPose with smooth idle-to-walk blending.
    function stride(g, ph, amt, speedRatio, turnRate) {
      const b = g.userData.bones; if (!b || (CREW[g.userData.who] && CREW[g.userData.who].stand)) return;
      if (amt <= 0.001) {
        applyIdlePose(g);
        return;
      }
      const holdLeft = !!g.userData.clipboard;
      const holdRight = !!g.userData.coffeeCup;
      const walkBlend = BIOMECH.smoothStep(0, 1, BIOMECH.clamp(amt, 0, 1));
      const pose = BIOMECH.computeWalkPose(
        ph,
        walkBlend,
        speedRatio === undefined ? 1 : speedRatio,
        g.userData.walkCalib,
        { holdLeft: holdLeft, holdRight: holdRight, style: g.userData.walkStyle, turnRate: turnRate || 0 }
      );
      const idleRef = g.userData.idleBase || IDLE_POSES.relaxed;
      const scaleInv = 1 / ((CREW[g.userData.who] && CREW[g.userData.who].scale) || 1);
      if (b.hips && g.userData.hipsRestPos) {
        b.hips.position.set(
          g.userData.hipsRestPos.x + pose.pelvisShiftX * scaleInv,
          g.userData.hipsRestPos.y + pose.pelvisBobY * scaleInv,
          g.userData.hipsRestPos.z
        );
      }
      function setBlended(bn, walkArr, idleKey, yxz) {
        if (!bn) return;
        if (yxz) bn.rotation.order = "YXZ";
        if (walkBlend >= 0.999) {
          bn.rotation.set(walkArr[0], walkArr[1], walkArr[2]);
          return;
        }
        const idl = (idleRef && idleRef[idleKey]) || [0, 0, 0];
        bn.rotation.set(
          idl[0] + (walkArr[0] - idl[0]) * walkBlend,
          idl[1] + (walkArr[1] - idl[1]) * walkBlend,
          idl[2] + (walkArr[2] - idl[2]) * walkBlend
        );
      }
      setBlended(b.hips, pose.hips, "hips", false);
      setBlended(b.spine03, pose.spine03, "spine03", false);
      setBlended(b.spine02, pose.spine02, "spine02", false);
      setBlended(b.spine01, pose.spine01, "spine01", false);
      ["l", "r"].forEach(function (sd) {
        const s = pose[sd];
        setBlended(b["upperleg01_" + sd], s.upperleg, "upperleg01_" + sd, false);
        setBlended(b["lowerleg01_" + sd], s.lowerleg, "lowerleg01_" + sd, false);
        setBlended(b["foot_" + sd], s.foot, "foot_" + sd, false);
        setBlended(b["toe1_1_" + sd], s.toe, "toe1_1_" + sd, false);
        setBlended(b["clavicle_" + sd], s.clavicle, "clavicle_" + sd, false);
        setBlended(b["upperarm01_" + sd], s.upperarm, "upperarm01_" + sd, true);
        setBlended(b["lowerarm01_" + sd], s.lowerarm, "lowerarm01_" + sd, true);
        setBlended(b["wrist_" + sd], s.wrist, "wrist_" + sd, false);
      });
      g.userData.walkNeckCounterYaw = pose.neckCounterYaw;
      // Preserve natural baked MPFB2 relaxed hand curl while walking; keep secure side-rail grip on clipboard hand.
      if (holdLeft) curlClipboardFingers(b, "l");
      else curlSideFingers(b, "l", 0.0);
      curlSideFingers(b, "r", holdRight ? 0.36 : 0.0);
    }
    // Helper: blends a bone's rotation smoothly toward [rx, ry, rz] (with optional YXZ order).
    function blendBoneRot(bn, target, alpha, yxz) {
      if (!bn || !target) return;
      if (yxz) bn.rotation.order = "YXZ";
      const k = BIOMECH.clamp(alpha, 0, 1);
      bn.rotation.x += (target[0] - bn.rotation.x) * k;
      bn.rotation.y += (target[1] - bn.rotation.y) * k;
      bn.rotation.z += (target[2] - bn.rotation.z) * k;
    }
    // Who is talking: the others turn their heads to the speaker; a line to Roger turns everyone to the player.
    const SPEAKER = { "Stan Dombrowski": "stan", "Devon Price": "devon", "Marek Nowak": "marek", "Hector Ruiz": "hector", "Glen Whitlock": "glen", "Dale Pruitt": "dale", "Linda Marsh": "linda" };
    // Where a crew line is heard from (game.html's opts.at): the speaker's head, following them as they move. Only the
    // locker room talk and the all-hands reactions (epi-narrator's mix); the manager, the PA and the office stay centered.
    function voiceAt(id) {
      if (!/^v_(lk|ah)_/.test(id) || /^v_ah_mgr_/.test(id)) return null;
      const line = STORY.LINES[id], sp = line && local.people && local.people[SPEAKER[line.speaker]];
      if (!sp) return null;
      const v = new THREE.Vector3();
      return function () { sp.getWorldPosition(v); v.y += sp.userData.seatY !== undefined ? 1.2 : 1.6; return v; };
    }
    function focusOn(id) {
      const line = STORY.LINES[id], ppl = local.people || {}, sp = line && ppl[SPEAKER[line.speaker]];
      if (!sp) return;
      const toRoger = /_rog$/.test(id);
      const spAt = sp.getWorldPosition(new THREE.Vector3());
      Object.keys(ppl).forEach(function (k) {
        const g = ppl[k];
        if (k === "dale" && local.dalePinned) return; // walking over to Roger
        if (id === "v_pa_allhands") return; // the PA is not Dale in the room
        if (g.getWorldPosition(new THREE.Vector3()).distanceTo(spAt) > 9) return; // out of earshot
        g.userData.lookAt = toRoger ? "player" : g === sp ? (g.userData.center || null) : sp;
      });
      if (toRoger && sp.userData.seatY === undefined) sp.userData.faceYaw = yawFrom(sp, camPos());
    }
    const camPos = function () { return K.camera.position; };
    function yawFrom(g, p) { const o = g.getWorldPosition(new THREE.Vector3()); return Math.atan2(p.x - o.x, p.z - o.z); }
    const wrapA = BIOMECH.wrapAngle;
    const tmpLook = new THREE.Vector3();
    const tmpPeer = new THREE.Vector3();
    const tmpSmokePos = new THREE.Vector3();
    const tmpSelfPos = new THREE.Vector3();
    const tmpHeadInv = new THREE.Matrix4();
    const tmpEyeTgt = new THREE.Vector3();
    const tmpEyeEuler = new THREE.Euler(0, 0, 0, "YXZ");
    const tmpEyeQ = new THREE.Quaternion();
    const smoothStep = BIOMECH.smoothStep;

    // Frame-driven, continuous, distance-locked walking controller (zero foot skating, smooth turns & head anticipation).
    function tickWalkPerson(g, dt) {
      const w = g.userData.walk;
      if (!w) return;
      const stepDt = BIOMECH.clamp(dt, 0, 0.1);
      if (w.idx >= w.pts.length) {
        // Smoothly ramp stride amplitude down to 0 so feet settle naturally to idle stance without freezing mid-air.
        w.curSpeed = Math.max(0, w.curSpeed - (w.targetSpeed / BIOMECH.DECEL_SEC) * stepDt);
        w.amp = Math.max(0, w.amp - stepDt / BIOMECH.DECEL_SEC);
        w.headLeadYaw *= Math.max(0, 1 - stepDt * 7);
        g.position.y = 0;
        if (w.amp <= 0.01) {
          g.userData.walking = false;
          g.userData.walk = null;
          g.userData.dirX = 0;
          g.userData.dirZ = 0;
          g.userData.walkNeckCounterYaw = 0;
          stride(g, w.phase, 0, 0);
          if (w.done) w.done();
        } else {
          stride(g, w.phase, w.amp, w.curSpeed / Math.max(0.2, w.targetSpeed));
        }
        return;
      }
      const target = w.pts[w.idx];
      const dx = target.x - g.position.x;
      const dz = target.z - g.position.z;
      const segDist = Math.hypot(dx, dz);
      // Total remaining distance to final waypoint (only slow down for the final stop, not intermediate corners).
      let remTotal = segDist;
      for (let j = w.idx; j < w.pts.length - 1; j++) {
        remTotal += Math.hypot(w.pts[j + 1].x - w.pts[j].x, w.pts[j + 1].z - w.pts[j].z);
      }
      const desiredYaw = segDist > 1e-4 ? Math.atan2(dx, dz) : g.rotation.y;
      const turn = BIOMECH.stepTurn(g.rotation.y, desiredYaw, stepDt, BIOMECH.MAX_TURN_RATE);
      g.rotation.y = turn.yaw;
      // Head-leads-turn anticipation: look into the current turn and slightly ahead toward the next waypoint near corners.
      let leadYaw = BIOMECH.wrapAngle(desiredYaw - g.rotation.y);
      if (w.idx + 1 < w.pts.length && segDist < 1.35) {
        const nxt = w.pts[w.idx + 1];
        const nxtYaw = Math.atan2(nxt.x - target.x, nxt.z - target.z);
        const cornerWeight = 1 - BIOMECH.clamp(segDist / 1.35, 0, 1);
        leadYaw = BIOMECH.wrapAngle(leadYaw + BIOMECH.wrapAngle(nxtYaw - desiredYaw) * cornerWeight * 0.65);
      }
      w.headLeadYaw += (BIOMECH.clamp(leadYaw * 0.65, -0.48, 0.48) - w.headLeadYaw) * Math.min(1, stepDt * 7.5);

      // Compute smoothly ramped speed: accelerate over 0.35 s, slightly ease on sharp corners, decelerate over final 0.30 s.
      const stopDist = 0.5 * w.targetSpeed * BIOMECH.DECEL_SEC + 0.08;
      const stopFactor = remTotal < stopDist ? BIOMECH.clamp(remTotal / stopDist, 0.16, 1) : 1;
      const turnFactor = 1 - 0.28 * BIOMECH.clamp(Math.abs(turn.err) / 1.2, 0, 1);
      const wantSpeed = w.targetSpeed * stopFactor * turnFactor;
      const accelRate = wantSpeed > w.curSpeed ? (w.targetSpeed / BIOMECH.ACCEL_SEC) : (w.targetSpeed / BIOMECH.DECEL_SEC);
      const dv = wantSpeed - w.curSpeed;
      const maxDv = accelRate * stepDt;
      w.curSpeed += Math.abs(dv) <= maxDv ? dv : Math.sign(dv) * maxDv;

      const stepDist = Math.min(segDist, Math.max(0, w.curSpeed * stepDt));
      if (segDist > 1e-4 && stepDist > 0) {
        const nx = dx / segDist, nz = dz / segDist;
        g.position.x += nx * stepDist;
        g.position.z += nz * stepDist;
        g.position.y = 0;
        g.userData.dirX = nx;
        g.userData.dirZ = nz;
      }
      // Strictly distance-locked stride phase matched to this worker's effective stride length (ZERO skating).
      const effStride = BIOMECH.STRIDE_LEN * ((g.userData.walkStyle && g.userData.walkStyle.strideScale) || 1.0);
      w.phase = BIOMECH.advanceStridePhase(w.phase, stepDist, effStride);
      g.userData.walkPhase = w.phase;
      const speedRatio = BIOMECH.clamp(w.curSpeed / Math.max(0.2, w.targetSpeed), 0, 1.2);
      const wantAmp = BIOMECH.clamp(speedRatio * 1.08, 0, 1);
      w.amp += (wantAmp - w.amp) * Math.min(1, stepDt * 9.5);
      stride(g, w.phase, w.amp, speedRatio, turn.turnRate);

      // Advance waypoint when reached (tight tolerance on final stop, smooth cornering radius on intermediate pts).
      const arriveTol = (w.idx === w.pts.length - 1) ? 0.045 : 0.16;
      if (segDist - stepDist <= arriveTol) {
        if (w.idx === w.pts.length - 1) {
          g.position.x = target.x;
          g.position.z = target.z;
          g.position.y = 0;
        }
        w.idx++;
      }
    }

    function tickPeople(dt) {
      const stepDt = BIOMECH.clamp(dt, 0, 0.1);
      const inOffice = phase === "take_envelope" || phase === "return_badge" || phase === "walk_out";
      const inAllHands = phase === "all_hands";
      const tensionTarget = inAllHands ? (local.allHandsTensionTarget || 0) : 0;
      local.allHandsTension = (local.allHandsTension || 0) + (tensionTarget - (local.allHandsTension || 0)) * Math.min(1, stepDt * 1.4);

      for (let i = 0; i < people.length; i++) {
        const g = people[i];
        if (!g.userData.body && !dress(g)) continue;
        if (!g.visible) continue;

        if (g.userData.walking && g.userData.walk) {
          tickWalkPerson(g, stepDt);
        } else if (g.userData.faceYaw !== undefined) {
          const tRes = BIOMECH.stepTurn(g.rotation.y, g.userData.faceYaw, stepDt, 2.8);
          g.rotation.y = tRes.yaw;
        }

        const b = g.userData.bones;
        let headPitch = 0;
        let headYawBias = 0;
        let spineTalkYaw = 0;
        const who = g.userData.who;
        const sd = g.userData.idleSeed || 1.0;
        const def = CREW[who];

        // Smooth speaking blend for every character when local.activeSpeaker matches them.
        const isTalking = local.activeSpeaker === who && !g.userData.walking;
        g.userData.talkBlend = (g.userData.talkBlend || 0) + ((isTalking ? 1 : 0) - (g.userData.talkBlend || 0)) * Math.min(1, stepDt * (isTalking ? 5.2 : 3.2));
        const tb = g.userData.talkBlend;

        if (b && !g.userData.walking) {
          const breath = BIOMECH.computeBreathing(runT, sd);
          const weightShift = BIOMECH.computeWeightShift(runT, sd);
          const seated = g.userData.seatY !== undefined || who === "linda";
          const base = g.userData.idleBase;
          const scaleInv = 1 / ((def && def.scale) || 1);

          // 0. Natural chest breathing (0.21-0.28 Hz) + aperiodic 6-11 s weight-shifting sway.
          const pfix = !seated ? g.userData.postureFix : null;
          if (b.spine02) b.spine02.rotation.x = (pfix ? pfix.spine02X : 0) + breath * 0.018;
          if (b.spine01) b.spine01.rotation.x = breath * 0.010;
          if (base && !seated) {
            const tension = g.userData.isAllHandsCrowd ? (local.allHandsTension || 0) : 0;
            const freezeSince = local.allHandsFreezeAt !== undefined ? Math.max(0, runT - local.allHandsFreezeAt) : -1;
            const lag = (sd % 1.0) * 0.55;
            const freezeK = g.userData.isAllHandsCrowd && freezeSince >= 0
              ? smoothStep(lag, lag + 0.65, freezeSince) * tension
              : 0;
            // Relaxed sway before bad news; freezes into tense heavy stillness once Glen announces staffing cuts.
            const shiftAmp = Math.max(0.15, (1 - 0.85 * freezeK) * (1 - 0.25 * tension));
            if (b.hips) {
              b.hips.rotation.z = (base.hips ? base.hips[2] : 0) + weightShift * 0.020 * shiftAmp;
              if (g.userData.hipsRestPos) {
                b.hips.position.set(
                  g.userData.hipsRestPos.x + weightShift * 0.016 * shiftAmp * scaleInv,
                  g.userData.hipsRestPos.y,
                  g.userData.hipsRestPos.z
                );
              }
            }
            if (b.spine03) {
              b.spine03.rotation.x = (base.spine03 ? base.spine03[0] : 0) + (pfix ? pfix.spine03X : 0) + tension * 0.022 + freezeK * 0.024;
              b.spine03.rotation.z = (base.spine03 ? base.spine03[2] : 0) - weightShift * 0.016 * shiftAmp;
              b.spine03.rotation.y = (base.spine03 ? base.spine03[1] : 0) + weightShift * 0.020 * shiftAmp;
            }
            // Subtle knee softening on the unloaded leg during weight shift.
            const kneeFix = pfix ? pfix.kneeX : 0;
            if (b.lowerleg01_l) b.lowerleg01_l.rotation.x = (base.lowerleg01_l ? base.lowerleg01_l[0] : 0.02) + kneeFix + Math.max(0, -weightShift) * 0.055 * shiftAmp;
            if (b.lowerleg01_r) b.lowerleg01_r.rotation.x = (base.lowerleg01_r ? base.lowerleg01_r[0] : 0.02) + kneeFix + Math.max(0, weightShift) * 0.055 * shiftAmp;
            // Reset full clavicle Euler from idle base every frame so additive speaking offsets never accumulate/twist.
            if (b.clavicle_l) {
              b.clavicle_l.rotation.x = base.clavicle_l ? base.clavicle_l[0] : 0;
              b.clavicle_l.rotation.y = base.clavicle_l ? base.clavicle_l[1] : 0;
              b.clavicle_l.rotation.z = (base.clavicle_l ? base.clavicle_l[2] : -0.02) + breath * 0.012 - freezeK * 0.018;
            }
            if (b.clavicle_r) {
              b.clavicle_r.rotation.x = base.clavicle_r ? base.clavicle_r[0] : 0;
              b.clavicle_r.rotation.y = base.clavicle_r ? base.clavicle_r[1] : 0;
              b.clavicle_r.rotation.z = (base.clavicle_r ? base.clavicle_r[2] : 0.02) - breath * 0.012 + freezeK * 0.018;
            }
          } else if (def && def.stand) {
            if (b.hips && g.userData.hipsRestPos) {
              b.hips.position.set(g.userData.hipsRestPos.x + weightShift * 0.008 * scaleInv, g.userData.hipsRestPos.y, g.userData.hipsRestPos.z);
              b.hips.rotation.set(0, 0, weightShift * 0.010);
            }
            if (b.spine03) {
              b.spine03.rotation.set(0.01 + breath * 0.008, weightShift * 0.012, -weightShift * 0.008);
            }
            if (b.clavicle_l) b.clavicle_l.rotation.set(0, 0, -0.015 + breath * 0.012);
            if (b.clavicle_r) b.clavicle_r.rotation.set(0, 0, 0.015 - breath * 0.012);
          } else if (seated) {
            if (b.spine03) {
              b.spine03.rotation.set((g.userData.seatedBase ? g.userData.seatedBase.spine03[0] : 0.02) + breath * 0.010, 0, -weightShift * 0.008);
            }
            if (b.clavicle_l) b.clavicle_l.rotation.set(0, 0, breath * 0.010);
            if (b.clavicle_r) b.clavicle_r.rotation.set(0, 0, -breath * 0.010);
          }

          // 1. Smoking coworker at the 5:41 AM smokers pad: relaxed contrapposto stance, ember pulse, exhale + cold-air breath vapor.
          if (g.userData.isSmoker) {
            const sm = BIOMECH.computeSmokerCycle(runT, g.userData.smokePhase || 0);
            if (b.hips && isFinite(sm.hipsZ)) b.hips.rotation.z = sm.hipsZ;
            if (b.spine03 && isFinite(sm.spineZ)) {
              b.spine03.rotation.x = sm.spineX;
              b.spine03.rotation.z = sm.spineZ;
            }
            if (b.clavicle_l && sm.clavL) b.clavicle_l.rotation.set(sm.clavL[0], sm.clavL[1], sm.clavL[2]);
            if (b.clavicle_r && sm.clavR) b.clavicle_r.rotation.set(sm.clavR[0], sm.clavR[1], sm.clavR[2]);
            if (b.upperarm01_r) { b.upperarm01_r.rotation.order = "YXZ"; b.upperarm01_r.rotation.set(sm.armR[0], sm.armR[1], sm.armR[2]); }
            if (b.lowerarm01_r) { b.lowerarm01_r.rotation.order = "YXZ"; b.lowerarm01_r.rotation.set(sm.elbR[0], sm.elbR[1], sm.elbR[2]); }
            if (b.wrist_r) b.wrist_r.rotation.set(sm.wristR[0], sm.wristR[1], sm.wristR[2]);
            curlSmokerFingers(b, sm.raise);
            if (b.upperarm01_l) { b.upperarm01_l.rotation.order = "YXZ"; b.upperarm01_l.rotation.set(sm.armL[0], sm.armL[1], sm.armL[2]); }
            if (b.lowerarm01_l) { b.lowerarm01_l.rotation.order = "YXZ"; b.lowerarm01_l.rotation.set(sm.elbL[0], sm.elbL[1], sm.elbL[2]); }
            if (g.userData.cigEmberMat) {
              g.userData.cigEmberMat.color.setRGB(1.0, 0.36 + sm.dragGlow * 0.50, 0.06 + sm.dragGlow * 0.24);
            }
            if (g.userData.cigLight) g.userData.cigLight.intensity = 0.28 + sm.dragGlow * 0.65;
            if (g.userData.cigEmber) {
              g.userData.smokeEmit = (g.userData.smokeEmit || 0) - stepDt;
              if (g.userData.smokeEmit <= 0) {
                g.userData.smokeEmit = 0.34;
                g.userData.cigEmber.getWorldPosition(tmpSmokePos);
                spawnSmoke(tmpSmokePos, 0.48, 2.4, 0.03, -0.02, 1.1);
              }
              if (sm.exhaling || sm.coldBreath) {
                g.userData.exhaleEmit = (g.userData.exhaleEmit || 0) - stepDt;
                if (g.userData.exhaleEmit <= 0) {
                  g.userData.exhaleEmit = sm.exhaling ? 0.16 : 0.24;
                  const o = g.getWorldPosition(tmpSmokePos);
                  o.y += 1.54;
                  o.x += Math.sin(g.rotation.y) * 0.26;
                  o.z += Math.cos(g.rotation.y) * 0.26;
                  spawnSmoke(o, sm.exhaling ? 0.64 : 0.46, sm.exhaling ? 2.5 : 1.8, Math.sin(g.rotation.y) * 0.16, Math.cos(g.rotation.y) * 0.16, sm.exhaling ? 0.95 : 0.70);
                }
              }
            }
            headPitch += sm.headPitch;
            headYawBias += sm.headYaw;
            if (g.userData.nodUntil && runT < g.userData.nodUntil) {
              const nk = 1 - (g.userData.nodUntil - runT) / 0.85;
              headPitch += Math.sin(nk * Math.PI) * 0.28;
            }
          }

          // 2. Badge-swipe arm raise at the lot door reader or hallway time clock.
          if (g.userData.badgeSwipeUntil && runT < g.userData.badgeSwipeUntil) {
            const sk = Math.sin(Math.min(1, (g.userData.badgeSwipeUntil - runT) / 0.65) * Math.PI);
            if (b.upperarm01_r) { b.upperarm01_r.rotation.order = "YXZ"; b.upperarm01_r.rotation.set(-0.78 * sk, 0.12 * sk, -0.04); }
            if (b.lowerarm01_r) { b.lowerarm01_r.rotation.order = "YXZ"; b.lowerarm01_r.rotation.set(-0.62 * sk, 0.18 * sk, 0); }
          }

          // 3. Press-floor operators (Press 1, 2, 3): 4-stage ram-synchronized tending loop.
          if (g.userData.pressTend && space && space.id === "plant_floor") {
            if (isPress(phase) && local.running) {
              g.userData.pressHalted = false;
              const ram = g.userData.pressRamNode ? node(g.userData.pressRamNode) : null;
              if (ram) {
                const ry = ram.position.y;
                if (g.userData.ramPrevY !== null) {
                  const dy = ry - g.userData.ramPrevY;
                  if (Math.abs(dy) > 0.0004) g.userData.ramSynced = true;
                  if (dy < -0.0005) g.userData.ramFalling = true;
                  else if (g.userData.ramFalling && dy > 0.0005) {
                    g.userData.ramFalling = false;
                    // Every 2nd ram stroke anchors the operator's retrieve/inspect stage (u = 0.46) directly to ram bottom-out.
                    g.userData.pressStrokeParity = ((g.userData.pressStrokeParity || 0) + 1) % 2;
                    if (g.userData.pressStrokeParity === 0) g.userData.pressCycleU = 0.46;
                  }
                }
                g.userData.ramPrevY = ry;
              }
              g.userData.pressCycleU = ((g.userData.pressCycleU || 0) + stepDt / 6.0) % 1.0;
              const pc = BIOMECH.computePressCycle(g.userData.pressCycleU, g.userData.tubSide || 1);
              g.rotation.y = (g.userData.pressBaseYaw || Math.PI) + pc.bodyYawDelta;
              if (b.upperarm01_l) { b.upperarm01_l.rotation.order = "YXZ"; b.upperarm01_l.rotation.set(pc.armL[0], pc.armL[1], pc.armL[2]); }
              if (b.lowerarm01_l) { b.lowerarm01_l.rotation.order = "YXZ"; b.lowerarm01_l.rotation.set(pc.elbL[0], pc.elbL[1], pc.elbL[2]); }
              if (b.upperarm01_r) { b.upperarm01_r.rotation.order = "YXZ"; b.upperarm01_r.rotation.set(pc.armR[0], pc.armR[1], pc.armR[2]); }
              if (b.lowerarm01_r) { b.lowerarm01_r.rotation.order = "YXZ"; b.lowerarm01_r.rotation.set(pc.elbR[0], pc.elbR[1], pc.elbR[2]); }
              if (b.lowerleg01_l) b.lowerleg01_l.rotation.x = pc.kneeX;
              if (b.lowerleg01_r) b.lowerleg01_r.rotation.x = pc.kneeX;
              if (b.spine03) {
                b.spine03.rotation.x = pc.spineX;
                b.spine03.rotation.y = pc.spineY;
              }
              if (g.userData.handBracket) g.userData.handBracket.visible = pc.hasBracket;
              if (b.wrist_l && pc.wristL) b.wrist_l.rotation.set(pc.wristL[0], pc.wristL[1], pc.wristL[2]);
              if (pc.hasBracket) {
                if (b.wrist_r) b.wrist_r.rotation.set(0.04, 0.14, 0.04);
                curlGripFingers(b, "r", 0.86, 0.78);
              } else {
                if (b.wrist_r && pc.wristR) b.wrist_r.rotation.set(pc.wristR[0], pc.wristR[1], pc.wristR[2]);
                else if (b.wrist_r) b.wrist_r.rotation.set(0.02, 0.16, 0.02);
                curlSideFingers(b, "r", 0.16, 0.45);
              }
              headPitch += pc.headPitch;
              headYawBias += pc.headYaw;
            } else if (!local.running) {
              if (!g.userData.pressHalted) {
                g.userData.pressHalted = true;
                if (g.userData.handBracket) g.userData.handBracket.visible = false;
                applyIdlePose(g);
                g.userData.faceYaw = (g.userData.pressBaseYaw || Math.PI) + (g.userData.tubSide || 1) * 0.65;
              }
              headPitch -= 0.26;
              headYawBias += Math.sin(runT * 0.85 + sd) * 0.16;
            }
          }

          // 3b. QC inspector at plant_floor_qc_bench: hold stamped steel bracket between left thumb & fingertips
          // while gauging its flange with a relaxed neutral ergonomic right caliper grip (zero wrist hyperextension).
          if (g.userData.qcInspect && space && space.id === "plant_floor") {
            if (isPress(phase) && local.running) {
              const cy = (runT + sd) % 7.2;
              const gaugeK = smoothStep(0.5, 1.4, cy) * (1 - smoothStep(4.2, 5.1, cy));
              const readK = smoothStep(4.8, 5.5, cy) * (1 - smoothStep(6.4, 7.0, cy));
              const tilt = Math.sin(runT * 1.9) * gaugeK;
              if (b.upperarm01_l) { b.upperarm01_l.rotation.order = "YXZ"; b.upperarm01_l.rotation.set(-0.34 - 0.04 * gaugeK, -0.06, 0.02); }
              if (b.lowerarm01_l) { b.lowerarm01_l.rotation.order = "YXZ"; b.lowerarm01_l.rotation.set(-1.02 - 0.06 * gaugeK, -0.32, 0.02); }
              if (b.wrist_l) b.wrist_l.rotation.set(0.02, 0.36 + 0.08 * tilt, -0.02);
              if (b.upperarm01_r) { b.upperarm01_r.rotation.order = "YXZ"; b.upperarm01_r.rotation.set(-0.32 - 0.06 * gaugeK + 0.03 * readK, 0.08 + 0.04 * gaugeK, -0.02); }
              if (b.lowerarm01_r) { b.lowerarm01_r.rotation.order = "YXZ"; b.lowerarm01_r.rotation.set(-0.90 - 0.08 * gaugeK + 0.06 * readK, 0.38 + 0.10 * gaugeK + 0.03 * Math.sin(runT * 4.2) * gaugeK, -0.02); }
              if (b.wrist_r) b.wrist_r.rotation.set(-0.04 + 0.04 * readK, -0.30 + 0.06 * tilt, -0.04);
              if (b.spine03) {
                b.spine03.rotation.x = 0.06 + 0.03 * gaugeK;
                b.spine03.rotation.y = -0.04 * gaugeK + 0.05 * readK;
              }
              headPitch += 0.20 + 0.05 * gaugeK - 0.04 * readK;
              headYawBias += -0.06 * gaugeK + 0.08 * readK;
            }
          }

          // 3c. Active rack-inspection patrol (Dale along south pallet racks & material handler on east racks):
          // scan upper/lower rack bays, tick off clipboard, then walk smoothly via calibrated walkPerson to next bay.
          if (g.userData.patrol && space && space.id === "plant_floor") {
            if (isPress(phase) && local.running) {
              const pat = g.userData.patrol;
              pat.dwellLeft -= stepDt;
              if (pat.dwellLeft <= 0) {
                pat.idx = (pat.idx + 1) % pat.stops.length;
                const nxt = pat.stops[pat.idx];
                pat.dwellLeft = nxt.dwell;
                walkPerson(g, [nxt.pos], pat.speed || 1.08, function () {
                  g.userData.faceYaw = nxt.faceYaw;
                });
              }
            }
          }
          if (g.userData.rackCheck && space && space.id === "plant_floor" && !g.userData.walking) {
            if (isPress(phase) && local.running) {
              const cy = (runT + sd * 1.4) % 8.4;
              const lookUpK = smoothStep(0.6, 1.5, cy) * (1 - smoothStep(3.4, 4.3, cy));
              const checkClipK = smoothStep(4.0, 4.8, cy) * (1 - smoothStep(7.2, 8.0, cy));
              const isRigger = who === "mat_handler";
              // Keep clipboard raised clearly at chest height; rigger cradles the board in his left supporting grip
              // while his right hand stays engaged at manifest level steadying/ticking items (zero dangling hand).
              const activeClip = isRigger ? (0.55 + 0.45 * checkClipK) : checkClipK;
              if (b.upperarm01_l) { b.upperarm01_l.rotation.order = "YXZ"; b.upperarm01_l.rotation.set(-0.22 - 0.12 * activeClip, -0.06, -0.06); }
              if (b.lowerarm01_l) { b.lowerarm01_l.rotation.order = "YXZ"; b.lowerarm01_l.rotation.set(-1.04 - 0.10 * activeClip, -0.30, 0.04); }
              if (b.wrist_l) b.wrist_l.rotation.set(0.02, 0.28, -0.02);
              if (isRigger) {
                if (b.upperarm01_r) { b.upperarm01_r.rotation.order = "YXZ"; b.upperarm01_r.rotation.set(-0.29 - 0.10 * checkClipK - 0.08 * lookUpK, 0.06 + 0.04 * checkClipK, 0.04); }
                if (b.lowerarm01_r) { b.lowerarm01_r.rotation.order = "YXZ"; b.lowerarm01_r.rotation.set(-0.84 - 0.12 * checkClipK - 0.08 * lookUpK, 0.32 + 0.08 * checkClipK + 0.04 * Math.sin(runT * 6.2) * checkClipK, -0.02); }
                if (b.wrist_r) b.wrist_r.rotation.set(0.14, -0.46, 0.12);
              } else {
                if (b.upperarm01_r) { b.upperarm01_r.rotation.order = "YXZ"; b.upperarm01_r.rotation.set(-0.14 - 0.24 * activeClip, 0.08 * activeClip, 0.02); }
                if (b.lowerarm01_r) { b.lowerarm01_r.rotation.order = "YXZ"; b.lowerarm01_r.rotation.set(-0.34 - 0.62 * activeClip, 0.48 * activeClip + 0.06 * Math.sin(runT * 6.8) * activeClip, -0.02); }
              }
              if (b.spine03) {
                b.spine03.rotation.x = 0.02 - 0.05 * lookUpK + 0.05 * activeClip;
                b.spine03.rotation.y = Math.sin(runT * 0.5 + sd) * 0.10;
              }
              headPitch += -0.24 * lookUpK + 0.20 * checkClipK;
              headYawBias += Math.sin(runT * 0.65 + sd) * 0.22 * (1 - checkClipK * 0.65);
            }
          }

          // 3d. Walk-out emotional beats: coworkers stationed quietly along Press 3 / main aisle subtly turn their
          // shoulders and heads toward Roger as he walks past with his locker box, offering a quiet sympathetic glance.
          if (g.userData.walkoutWatcher && phase === "walk_out" && space && space.id === "plant_floor") {
            const pPos = camPos();
            g.getWorldPosition(tmpSelfPos);
            const distToRoger = Math.hypot(pPos.x - tmpSelfPos.x, pPos.z - tmpSelfPos.z);
            const baseYaw = isFinite(g.userData.baseYaw) ? g.userData.baseYaw : g.rotation.y;
            if (distToRoger < 20.0 && g.userData.glancedAt < 0) {
              g.userData.glancedAt = runT;
            }
            if (g.userData.glancedAt >= 0) {
              const dtG = runT - g.userData.glancedAt;
              if (dtG < 5.5 && distToRoger < 21.0) {
                const yawToRoger = Math.atan2(pPos.x - tmpSelfPos.x, pPos.z - tmpSelfPos.z);
                const turnDelta = BIOMECH.clamp(wrapA(yawToRoger - baseYaw), -0.95, 0.95);
                g.userData.faceYaw = baseYaw + turnDelta * 0.62;
                g.userData.lookAt = "player";
                // Subtle empathetic slow nod as Roger passes.
                const sympNod = Math.sin(BIOMECH.clamp((dtG - 0.6) / 1.4, 0, 1) * Math.PI) * 0.07;
                headPitch += 0.04 + sympNod;
              } else {
                g.userData.faceYaw = baseYaw;
                g.userData.lookAt = null;
                headPitch += 0.16;
              }
            } else {
              g.userData.faceYaw = baseYaw;
              headPitch += 0.06;
            }
          }

          // 4. Expressive speaking choreography for ALL story speakers (Stan, Devon, Marek, Hector, Glen, Dale, Linda).
          const isStorySpeaker = who === "stan" || who === "devon" || who === "marek" || who === "hector" || who === "glen" || who === "dale" || who === "linda";
          const pushK = who === "linda" && local.lindaPushUntil && runT < local.lindaPushUntil
            ? Math.sin(Math.min(1, (local.lindaPushUntil - runT) / 1.15) * Math.PI) : 0;
          if (isStorySpeaker && !g.userData.pressTend && !g.userData.rackCheck && !g.userData.walkoutWatcher) {
            const gest = BIOMECH.computeSpeakerGesture(who, runT, sd, tb, { seated: g.userData.seatY !== undefined, pushK: pushK });
            if (b.jaw) b.jaw.rotation.x = gest.jaw;
            if (tb > 0.005 || pushK > 0.005) {
              const armAlpha = Math.min(1, stepDt * 7.5);
              if (who === "linda") {
                // Linda's rest arms sit on the desk at identity; set her gestures directly scaled by tb / pushK.
                if (b.spine03) { b.spine03.rotation.x = gest.spineX + breath * 0.010; b.spine03.rotation.y = gest.spineY; }
                blendBoneRot(b.upperarm01_r, gest.armR, armAlpha, true);
                blendBoneRot(b.lowerarm01_r, gest.elbR, armAlpha, true);
                blendBoneRot(b.wrist_r, gest.wristR, armAlpha, false);
                blendBoneRot(b.upperarm01_l, gest.armL, armAlpha, true);
                blendBoneRot(b.lowerarm01_l, gest.elbL, armAlpha, true);
                blendBoneRot(b.wrist_l, gest.wristL, armAlpha, false);
              } else {
                const restRef = g.userData.seatedBase || g.userData.execBase || base || IDLE_POSES.relaxed;
                const mix = function (idleArr, talkArr) {
                  const a0 = idleArr || [0, 0, 0];
                  if (!talkArr) return a0;
                  return [a0[0] + (talkArr[0] - a0[0]) * tb, a0[1] + (talkArr[1] - a0[1]) * tb, a0[2] + (talkArr[2] - a0[2]) * tb];
                };
                if (b.spine03) {
                  b.spine03.rotation.x += gest.spineX;
                  b.spine03.rotation.y += gest.spineY;
                }
                if (b.clavicle_l && gest.clavL) {
                  b.clavicle_l.rotation.y = BIOMECH.clamp(b.clavicle_l.rotation.y + gest.clavL[1], -0.12, 0.12);
                  b.clavicle_l.rotation.z = BIOMECH.clamp(b.clavicle_l.rotation.z + gest.clavL[2], -0.12, 0.12);
                }
                if (b.clavicle_r && gest.clavR) {
                  b.clavicle_r.rotation.y = BIOMECH.clamp(b.clavicle_r.rotation.y + gest.clavR[1], -0.12, 0.12);
                  b.clavicle_r.rotation.z = BIOMECH.clamp(b.clavicle_r.rotation.z + gest.clavR[2], -0.12, 0.12);
                }
                if (gest.armL) blendBoneRot(b.upperarm01_l, mix(restRef.upperarm01_l, gest.armL), armAlpha, true);
                if (gest.elbL) blendBoneRot(b.lowerarm01_l, mix(restRef.lowerarm01_l, gest.elbL), armAlpha, true);
                if (gest.wristL) blendBoneRot(b.wrist_l, mix(restRef.wrist_l, gest.wristL), armAlpha, false);
                if (gest.armR) blendBoneRot(b.upperarm01_r, mix(restRef.upperarm01_r, gest.armR), armAlpha, true);
                if (gest.elbR) blendBoneRot(b.lowerarm01_r, mix(restRef.lowerarm01_r, gest.elbR), armAlpha, true);
                if (gest.wristR) blendBoneRot(b.wrist_r, mix(restRef.wrist_r, gest.wristR), armAlpha, false);
              }
              headPitch += gest.headPitch;
              headYawBias += gest.headYaw;
              spineTalkYaw += gest.spineY;
            } else if (!g.userData.badgeSwipeUntil || runT >= g.userData.badgeSwipeUntil) {
              // Smoothly relax arms back to character's natural idle/seated/executive base when done speaking.
              const restRef = who === "linda"
                ? (g.userData.lindaDeskBase || { upperarm01_l: [-0.09, -0.06, 0.05], lowerarm01_l: [-0.07, -0.10, 0.02], wrist_l: [-0.10, -0.08, 0.04], upperarm01_r: [0.02, 0.02, -0.02], lowerarm01_r: [0.02, 0.05, 0], wrist_r: [-0.12, 0.05, -0.05] })
                : (g.userData.seatedBase || g.userData.execBase || base);
              if (restRef) {
                const relaxAlpha = Math.min(1, stepDt * 4.2);
                const tDef = g.userData.isAllHandsCrowd ? (local.allHandsTension || 0) : 0;
                const defPose = tDef > 0.15 && who !== "glen" && who !== "dale" && !g.userData.holdsCoffee ? IDLE_POSES.clasped : null;
                const targetOf = function (k) {
                  const r0 = restRef[k] || [0, 0, 0];
                  const armFix = (pfix && (k === "upperarm01_l" || k === "upperarm01_r")) ? pfix.armX : 0;
                  if (!defPose || !defPose[k] || g.userData.idlePose === "crossed" || g.userData.idlePose === "clasped") {
                    return armFix ? [r0[0] + armFix, r0[1], r0[2]] : r0;
                  }
                  const rd = defPose[k];
                  const m = smoothStep(0.25, 0.90, tDef);
                  return [r0[0] + (rd[0] - r0[0]) * m + armFix, r0[1] + (rd[1] - r0[1]) * m, r0[2] + (rd[2] - r0[2]) * m];
                };
                blendBoneRot(b.upperarm01_l, targetOf("upperarm01_l"), relaxAlpha, true);
                blendBoneRot(b.lowerarm01_l, targetOf("lowerarm01_l"), relaxAlpha, true);
                blendBoneRot(b.wrist_l, targetOf("wrist_l"), relaxAlpha, false);
                blendBoneRot(b.upperarm01_r, targetOf("upperarm01_r"), relaxAlpha, true);
                blendBoneRot(b.lowerarm01_r, targetOf("lowerarm01_r"), relaxAlpha, true);
                blendBoneRot(b.wrist_r, targetOf("wrist_r"), relaxAlpha, false);
              }
            }
          } else if (g.userData.isAllHandsCrowd && base && !g.userData.holdsCoffee && (!g.userData.badgeSwipeUntil || runT >= g.userData.badgeSwipeUntil)) {
            // Non-speaker Break Room crowd coworkers draw hands cleanly into an anxious clasp when Glen announces Line 4 cuts.
            const tDef = local.allHandsTension || 0;
            if (tDef > 0.15 && g.userData.idlePose !== "crossed" && g.userData.idlePose !== "clasped") {
              const defPose = IDLE_POSES.clasped;
              const relaxAlpha = Math.min(1, stepDt * 3.8);
              const m = smoothStep(0.25, 0.90, tDef);
              const targetOf = function (k) {
                const r0 = base[k] || [0, 0, 0];
                const rd = defPose[k] || r0;
                return [r0[0] + (rd[0] - r0[0]) * m, r0[1] + (rd[1] - r0[1]) * m, r0[2] + (rd[2] - r0[2]) * m];
              };
              blendBoneRot(b.upperarm01_l, targetOf("upperarm01_l"), relaxAlpha, true);
              blendBoneRot(b.lowerarm01_l, targetOf("lowerarm01_l"), relaxAlpha, true);
              blendBoneRot(b.wrist_l, targetOf("wrist_l"), relaxAlpha, false);
              blendBoneRot(b.upperarm01_r, targetOf("upperarm01_r"), relaxAlpha, true);
              blendBoneRot(b.lowerarm01_r, targetOf("lowerarm01_r"), relaxAlpha, true);
              blendBoneRot(b.wrist_r, targetOf("wrist_r"), relaxAlpha, false);
            }
          }

          // 4a. Break Room coworkers holding a morning paper coffee cup sip casually before bad news, then freeze low,
          // with delicate rising warm coffee steam wisps above the cup rim.
          if (g.userData.holdsCoffee && !isTalking) {
            const tens = local.allHandsTension || 0;
            const sipCy = (runT + sd * 1.9) % 10.5;
            const sipK = tens < 0.35 ? smoothStep(1.8, 2.7, sipCy) * (1 - smoothStep(3.3, 4.2, sipCy)) : 0;
            const freezeDrop = smoothStep(0.35, 0.85, tens);
            if (g.userData.seatedAtTable && g.userData.coffeeGrounded) {
              // Seated at Break Room table with cup grounded flush at 0.750 m: keep right hand resting calmly on tabletop clear of the cup.
              const sr = g.userData.seatedBase;
              if (sr) {
                blendBoneRot(b.upperarm01_r, sr.upperarm01_r, Math.min(1, stepDt * 5), true);
                blendBoneRot(b.lowerarm01_r, sr.lowerarm01_r, Math.min(1, stepDt * 5), true);
                blendBoneRot(b.wrist_r, sr.wrist_r, Math.min(1, stepDt * 5), false);
              }
            } else if (g.userData.seatedAtTable) {
              // Seated at Break Room table: hold paper coffee cup comfortably above the 0.75 m tabletop with elevated elbow.
              blendBoneRot(b.upperarm01_r, [-0.58 - 0.20 * sipK + 0.04 * freezeDrop, 0.10, 0.02], Math.min(1, stepDt * 5), true);
              blendBoneRot(b.lowerarm01_r, [-0.88 - 0.24 * sipK + 0.10 * freezeDrop, 0.28 + 0.14 * sipK, -0.03], Math.min(1, stepDt * 5), true);
              blendBoneRot(b.wrist_r, [0.06 + 0.12 * sipK - 0.03 * freezeDrop, 0.04, 0.04], Math.min(1, stepDt * 5), false);
            } else {
              blendBoneRot(b.upperarm01_r, [-0.14 - 0.34 * sipK + 0.06 * freezeDrop, 0.06, -0.05], Math.min(1, stepDt * 5), true);
              blendBoneRot(b.lowerarm01_r, [-1.18 - 0.36 * sipK + 0.22 * freezeDrop, 0.24 + 0.16 * sipK, -0.03], Math.min(1, stepDt * 5), true);
              blendBoneRot(b.wrist_r, [0.08 + 0.14 * sipK - 0.04 * freezeDrop, 0.04, 0.04], Math.min(1, stepDt * 5), false);
            }
            if (g.userData.coffeeCup && g.userData.seatedAtTable) {
              g.userData.coffeeSteamEmit = (g.userData.coffeeSteamEmit || 0) - stepDt;
              if (g.userData.coffeeSteamEmit <= 0) {
                g.userData.coffeeSteamEmit = 0.42;
                g.userData.coffeeCup.getWorldPosition(tmpSmokePos);
                tmpSmokePos.y += 0.125;
                spawnSmoke(tmpSmokePos, 0.32, 1.85, 0.015, 0.01, 0.85);
              }
            }
          }

          // 4b. Linda Marsh direct steady eye contact lifted onto Roger when speaking or listening,
          // with only a brief quiet glance down toward the folder when silent.
          if (who === "linda" && inOffice) {
            if (!g.userData.lookAt) g.userData.lookAt = "player";
            // Compensate investor_exec_f's downward-tilted baked head posture so her eyes meet Roger's directly.
            headPitch -= 0.16;
            const folderCycle = (runT * 0.20 + 0.4) % 1;
            const folderGlance = (1 - tb) * (1 - pushK) * smoothStep(0.66, 0.78, folderCycle) * (1 - smoothStep(0.88, 0.98, folderCycle));
            headPitch += folderGlance * 0.14;
          }

          // 5. Dale Pruitt in the office: relaxed lowered arms at sides/belt (never stiff chicken-wing) and
          // natural subtle glances alternating between Roger and Linda instead of staring sideways at the wall.
          if (who === "dale" && (inOffice || (inAllHands && local.dalePinned))) {
            const daleTalk = tb > 0.25;
            if (inOffice) {
              // Keep Dale's gaze grounded between Roger and Linda rather than snapping sharply toward the side wall.
              g.userData.lookAt = local.activeSpeaker === "linda" ? (Math.sin(runT * 0.65) > 0.2 ? local.linda : "player") : "player";
            }
            if (!daleTalk) {
              const avert = smoothStep(0.15, 0.70, Math.sin(runT * 0.48 + 0.6));
              headPitch += 0.10 * avert;
              headYawBias += 0.08 * Math.sin(runT * 0.38 + 1.1) * avert;
            }
          }

          // 6. Listener micro-life: subtle acknowledgment nods + Break Room tense sideways glances at coworkers.
          if (local.activeSpeaker && !isTalking && !g.userData.pressTend && !g.userData.qcInspect && !g.userData.rackCheck) {
            const nodCy = (runT + sd * 2.1) % (5.4 + (sd % 2.8));
            if (nodCy < 0.75) {
              headPitch += Math.sin((nodCy / 0.75) * Math.PI) * 0.085;
            }
            // Subtle occasional natural glance-away micro-saccade.
            const sacCy = (runT + sd * 3.7) % (7.2 + (sd % 3.1));
            if (sacCy > 5.8 && sacCy < 6.9) {
              const sk = Math.sin(((sacCy - 5.8) / 1.1) * Math.PI);
              headYawBias += (sd % 2 > 1 ? 1 : -1) * 0.10 * sk;
            }
          }
          if (g.userData.isAllHandsCrowd && local.allHandsTension > 0.25 && !isTalking) {
            const tens = local.allHandsTension;
            const freezeSince = local.allHandsFreezeAt !== undefined ? Math.max(0, runT - local.allHandsFreezeAt) : -1;
            const lag = (sd % 1.0) * 0.55;
            // Lower gaze/shoulders in heavy silence; exchange staggered uneasy side-glances right when Line 4 cuts hit.
            headPitch += 0.16 * tens;
            if (b.spine03) b.spine03.rotation.x += 0.036 * tens;
            let gk = 0;
            if (freezeSince >= 0 && g.userData.glancePeer) {
              // Immediate staggered uneasy side-glance wave (0.35..3.2 s after staffing announcement) + repeating glances.
              const firstStart = 0.35 + lag;
              const firstGlance = smoothStep(firstStart, firstStart + 0.40, freezeSince) * (1 - smoothStep(firstStart + 2.10, firstStart + 2.75, freezeSince));
              const glCy = (freezeSince + sd * 1.7) % (4.8 + (sd % 1.8));
              const repeatGlance = glCy > 2.4 && glCy < 4.3 ? Math.sin(((glCy - 2.4) / 1.9) * Math.PI) : 0;
              gk = Math.max(firstGlance, repeatGlance);
            }
            if (gk > 0.01 && g.userData.glancePeer) {
              g.getWorldPosition(tmpSelfPos);
              g.userData.glancePeer.getWorldPosition(tmpPeer);
              const peerYaw = wrapA(Math.atan2(tmpPeer.x - tmpSelfPos.x, tmpPeer.z - tmpSelfPos.z) - g.rotation.y);
              headYawBias += BIOMECH.clamp(peerYaw, -0.82, 0.82) * 0.86 * gk * tens;
            }
          }
        } else if (b && g.userData.walking && b.jaw) {
          b.jaw.rotation.x = 0;
        }

        // 7. Cervical-thoracic gaze chain: smoothly distribute yaw & pitch across spine01, neck01, and head.
        const head = b && b.head; if (!head) continue;
        let wantYaw = 0;
        let wantPitch = headPitch;
        if (g.userData.walking && g.userData.walk) {
          wantYaw = (g.userData.walk.headLeadYaw || 0) + (g.userData.walkNeckCounterYaw || 0);
          wantPitch = 0;
        } else {
          const t = g.userData.lookAt === "player"
            ? camPos()
            : g.userData.lookAt && g.userData.lookAt.isObject3D
              ? g.userData.lookAt.getWorldPosition(tmpLook)
              : g.userData.lookAt;
          if (t) {
            g.getWorldPosition(tmpSelfPos);
            const horiz = Math.hypot(t.x - tmpSelfPos.x, t.z - tmpSelfPos.z);
            wantYaw = BIOMECH.clamp(wrapA(Math.atan2(t.x - tmpSelfPos.x, t.z - tmpSelfPos.z) - g.rotation.y), -0.85, 0.85);
            // Natural vertical elevation pitch (e.g., seated Devon looks UP at standing speakers!).
            const selfEyeY = tmpSelfPos.y + (g.userData.seatY !== undefined || who === "linda" ? 1.18 : 1.62);
            const targetEyeY = g.userData.lookAt === "player"
              ? t.y
              : (g.userData.lookAt && g.userData.lookAt.isObject3D
                  ? t.y + (g.userData.lookAt.userData.seatY !== undefined || g.userData.lookAt.userData.who === "linda" ? 1.18 : 1.62)
                  : t.y);
            if (horiz > 0.35 && isFinite(targetEyeY)) {
              const elevPitch = -Math.atan2(targetEyeY - selfEyeY, horiz);
              wantPitch += BIOMECH.clamp(elevPitch, -0.32, 0.28);
            }
          }
          wantYaw = BIOMECH.clamp(wantYaw + headYawBias, -0.92, 0.92);
        }
        wantPitch = BIOMECH.clamp(wantPitch, -0.42, 0.42);
        g.userData.headYaw = (g.userData.headYaw || 0) + (wantYaw - (g.userData.headYaw || 0)) * Math.min(1, stepDt * 4.8);
        g.userData.headPitch = (g.userData.headPitch || 0) + (wantPitch - (g.userData.headPitch || 0)) * Math.min(1, stepDt * 5.2);
        const chainGaze = BIOMECH.computeGazeChain(g.userData.headYaw, g.userData.headPitch);
        if (!g.userData.walking && b.spine01 && !g.userData.pressTend) {
          b.spine01.rotation.y = chainGaze.spineYaw + spineTalkYaw * 0.25;
        }
        if (b.neck01) {
          b.neck01.rotation.y = chainGaze.neckYaw;
          b.neck01.rotation.x = chainGaze.neckPitch;
        }
        head.rotation.y = chainGaze.headYaw;
        head.rotation.x = chainGaze.headPitch;
        // 7b. Symmetric binocular eye convergence onto the active gaze target, applied relative to each eye's baked rest quaternion.
        if (b.eye_l && b.eye_r && !g.userData.walking && (who === "linda" || g.userData.lookAt === "player")) {
          const eyeWorldTarget = g.userData.lookAt === "player"
            ? camPos()
            : g.userData.lookAt && g.userData.lookAt.isObject3D
              ? g.userData.lookAt.getWorldPosition(tmpLook)
              : null;
          if (eyeWorldTarget) {
            const eyeParent = b.eye_l.parent || head;
            eyeParent.updateMatrixWorld(true);
            tmpHeadInv.copy(eyeParent.matrixWorld).invert();
            tmpEyeTgt.copy(eyeWorldTarget).applyMatrix4(tmpHeadInv);
            const verg = BIOMECH.computeEyeVergence(
              [tmpEyeTgt.x, tmpEyeTgt.y, tmpEyeTgt.z],
              [b.eye_l.position.x, b.eye_l.position.y, b.eye_l.position.z],
              [b.eye_r.position.x, b.eye_r.position.y, b.eye_r.position.z],
              who === "linda" ? { yawBias: 0, convergeBias: 0, pitchBias: -0.145, maxYaw: 0.14, maxPitch: 0.075, symmetricLock: true } : { yawBias: 0, maxYaw: 0.22, maxPitch: 0.14 }
            );
            tmpEyeEuler.set(verg.l[0], verg.l[1], 0, "YXZ");
            tmpEyeQ.setFromEuler(tmpEyeEuler);
            if (g.userData.eyeRestL) b.eye_l.quaternion.copy(g.userData.eyeRestL).multiply(tmpEyeQ);
            else b.eye_l.quaternion.copy(tmpEyeQ);
            tmpEyeEuler.set(verg.r[0], verg.r[1], 0, "YXZ");
            tmpEyeQ.setFromEuler(tmpEyeEuler);
            if (g.userData.eyeRestR) b.eye_r.quaternion.copy(g.userData.eyeRestR).multiply(tmpEyeQ);
            else b.eye_r.quaternion.copy(tmpEyeQ);
            if (who === "linda") {
              // Level investor_exec_f's baked left-lid tilt and relax both upper eyelids ~10% calmer
              // so her eyes stay 100% locked on Roger without showing startled sclera above the irises.
              const lidDroop = 0.145;
              if (b.lid_upper_l) b.lid_upper_l.rotation.set(-0.085 + lidDroop, 0, 0);
              if (b.lid_upper_r) b.lid_upper_r.rotation.set(lidDroop, 0, 0);
              if (b.lid_lower_l) b.lid_lower_l.rotation.set(0.03, 0, 0);
              if (b.lid_lower_r) b.lid_lower_r.rotation.set(0, 0, 0);
            }
          }
        }
      }
    }

    // ---------- The locker room (ACT1_STORY.md section 14.1) ----------
    // Four of the first shift gather between the lockers and the oak bench: Devon seated on the bench
    // (plant_locker_talk_0) looking up at the standing crew (Stan, Marek, Hector on plant_locker_talk_1..3).
    function buildLockerCrew(props) {
      const lk = wp("plant_entrance_locker");
      const c = node("plant_locker_talk_center") ? wp("plant_locker_talk_center").setY(0) : new THREE.Vector3(lk.x - 2.9, 0, lk.z - 1.6);
      const spots = { devon: [-0.7, -0.6], stan: [0.75, -0.55], marek: [0.85, 0.6], hector: [-0.8, 0.45] };
      local.people = {};
      Object.keys(spots).forEach(function (who, i) {
        const mk = node("plant_locker_talk_" + i);
        const at = mk ? wp("plant_locker_talk_" + i).setY(0) : new THREE.Vector3(c.x + spots[who][0], 0, c.z + spots[who][1]);
        const isSeated = !!((mk && mk.userData.seat) || (!mk && who === "devon"));
        // Rotate bench-seated worker 90 degrees so he sits cleanly ACROSS the X-aligned oak locker bench
        // (facing +Z into the open aisle with both boots grounded on the VCT floor and zero bench-slat clipping).
        const initYaw = isSeated ? 0 : Math.atan2(c.x - at.x, c.z - at.z);
        const g = figure(props, who, at, initYaw);
        if (isSeated) {
          g.userData.seatY = mk && isFinite(mk.userData.seatY) ? mk.userData.seatY : 0.46;
          if (g.userData.body) sitDown(g);
        }
        g.userData.center = c.clone().setY(1.6);
        local.people[who] = g;
      });
      local.talkCenter = c;
    }
    // Staggered visible departure of Devon, Stan, Marek, and Hector toward the locker room exit corridor.
    function departLockerCrew() {
      const ppl = local.people || {};
      const order = ["devon", "stan", "marek", "hector"];
      const exitPts = space && space.real
        ? [toSpaceWorld(20.2, -11.5), toSpaceWorld(18.0, -11.5), toSpaceWorld(9.5, -11.5)]
        : [wp("plant_entrance_time_clock").setY(0)];
      order.forEach(function (who, idx) {
        const g = ppl[who];
        if (!g || !g.visible) return;
        later(0.25 + idx * 0.48, function () {
          if (!space || space.id !== "plant_entrance" || !g.visible) return;
          standUpFromBench(g);
          g.userData.lookAt = null;
          let pts = exitPts.slice();
          if (space.real) {
            if (who === "hector") pts = [toSpaceWorld(26.85, -12.3), toSpaceWorld(26.85, -11.5)].concat(exitPts);
            else if (who === "stan") pts = [toSpaceWorld(26.8, -11.5)].concat(exitPts);
            else if (who === "marek" || who === "devon") pts = [toSpaceWorld(25.0, -11.55)].concat(exitPts);
          }
          walkPerson(g, pts, 1.15 + idx * 0.04, function () { g.visible = false; });
        });
      });
    }
    // About 75 s of talk; it ends with Stan asking Roger, then Roger's thought, and the locker opens to him.
    function startLockerTalk() {
      local.flyerTalkCanceled = true;
      if (ctx.audio && ctx.audio.clearVoiceQueue) ctx.audio.clearVoiceQueue(true);
      chain(["v_lk_stan_doughnuts", 0.3, "v_lk_devon_contract", 0.4, "v_lk_marek_suits", 0.5, "v_lk_hector_house", 0.4,
        "v_lk_stan_bathrooms", 0.5, "v_lk_devon_quarter", 0.4, "v_lk_marek_four", 0.6, "p_lk_suits", 0.4,
        "v_lk_hector_friday", 0.3, "v_lk_marek_friday", 0.8, "v_lk_stan_rog", 0.5, "v_lk_marek_coffee", 0.6, "p_lk_doughnuts",
        function () {
          const ppl = local.people || {};
          Object.keys(ppl).forEach(function (k) { const g = ppl[k]; g.userData.lookAt = g.userData.center || null; });
          if (ppl.stan && local.talkCenter) ppl.stan.userData.faceYaw = yawFrom(ppl.stan, local.talkCenter);
        }], function () {
          local.talkDone = true;
          departLockerCrew();
        });
    }

    // ---------- The all-hands, in the floor's break area by the water cooler ----------
    // The plant manager on a pallet with his back to the south wall; the crowd in two loose rows facing him; the
    // player's spot at the back. epi-plant's plant_floor_allhands_stage when the floor has it.
    // Arranged so no two figures sharing a base archetype stand side-by-side or directly behind one another.
    const CROWD = [
      ["extra_d", 2.9, -0.75], ["extra_a", 2.9, -0.25], ["extra_b", 2.9, 0.25], ["extra_c", 2.9, 0.75],
      ["marek", 4.4, -0.55], ["stan", 4.4, -0.18], ["hector", 4.4, 0.2], ["devon", 4.4, 0.58], ["dale", 3.4, 1.25]
    ];
    // epi-plant's marks when the floor has them: plant_floor_allhands_stage (on its pallets, userData.standY),
    // plant_floor_allhands_crowd_0..7 (two arcs; the extras take the front one), _player and _zone.
    function stageAt() {
      if (node("plant_floor_allhands_stage")) return wp("plant_floor_allhands_stage").setY(0);
      return wp("plant_floor_office_door").add(new THREE.Vector3(-13.9, 0, 0.65)).setY(0);
    }
    const crowdSpot = function (S, r, a) { return new THREE.Vector3(S.x + Math.sin(a) * r, 0, S.z - Math.cos(a) * r); };
    function playerSpot() { return node("plant_floor_allhands_player") ? wp("plant_floor_allhands_player").setY(0) : crowdSpot(stageAt(), 6.0, 0.08); }
    const CROWD_MARK = { extra_d: 0, extra_a: 1, extra_b: 2, extra_c: 3, marek: 4, stan: 5, hector: 6, devon: 7 };
    function crowdAt(S, c) {
      const i = CROWD_MARK[c[0]], mk = "plant_floor_allhands_crowd_" + i;
      if (i !== undefined && node(mk)) return wp(mk).setY(0);
      if (c[0] === "dale" && node("plant_floor_allhands_crowd_0")) {
        // Beside the crowd on the office's side, a step back from the front arc.
        const toCrowd = wp("plant_floor_allhands_crowd_0").sub(S).setY(0), side = new THREE.Vector3(-toCrowd.z, 0, toCrowd.x).normalize();
        const office = wp("plant_floor_office_door").sub(S); if (side.dot(office) < 0) side.negate();
        return S.clone().add(toCrowd.multiplyScalar(0.9)).addScaledVector(side, 3.2);
      }
      return crowdSpot(S, c[1], c[2]);
    }
    // walk: the crew already on the floor walk over from where they are (the PA has just called them).
    function buildCrowd(props, walk) {
      const S = stageAt(), mark = node("plant_floor_allhands_stage");
      local.stage = S;
      let standY = 0.14;
      if (mark) {
        const pal = node("plant_floor_allhands_pallets");
        standY = isFinite(mark.userData.standY) ? mark.userData.standY : pal && isFinite(pal.userData.standY) ? pal.userData.standY : 0.276;
        local.pallet = pal || mark;
      } else local.pallet = box(1.2, 0.14, 1.0, 0x8a6a42, S.x, 0.07, S.z, props, { roughness: 0.95 });
      const mid = new THREE.Vector3(); let n = 0;
      CROWD.forEach(function (c) { if (c[0] !== "dale") { mid.add(crowdAt(S, c)); n++; } });
      mid.divideScalar(n);
      const glen = figure(props, "glen", new THREE.Vector3(S.x, standY, S.z), Math.atan2(mid.x - S.x, mid.z - S.z));
      glen.userData.center = mid.clone().setY(1.6);
      local.people.glen = glen;
      CROWD.forEach(function (c) {
        const at = crowdAt(S, c), yaw = Math.atan2(S.x - at.x, S.z - at.z);
        let g = local.people[c[0]];
        if (g) {
          g.userData.pressTend = false;
          g.userData.pressHalted = false;
          if (g.userData.handBracket) g.userData.handBracket.visible = false;
        }
        if (g && walk) {
          walkPerson(g, [at], c[0] === "dale" ? 1.4 : 1.25, function () { g.userData.faceYaw = yaw; g.userData.lookAt = glen; });
          return;
        }
        if (g) { g.position.copy(at); g.rotation.y = yaw; } else g = local.people[c[0]] = figure(props, c[0], at, yaw);
        g.userData.faceYaw = yaw; g.userData.lookAt = glen;
      });
    }
    // Collision-verified packed 12-worker Break Room all-hands layout (plant_entrance breakRoom: x [-8.0, -1.0], z [-11.0, -4.2]):
    // 9 standing workers strictly clear >= 0.38 m of plant_brk_tables, plant_brk_chair_stack, plant_brk_fan, and walls,
    // plus 3 workers seated naturally on the blue Break Room chairs at the North (-4.55, -9.42) & South (-3.65, -5.18)
    // tables turning their heads toward Glen (with extra_f holding a steaming paper coffee cup), >= 0.72 m pairwise
    // spacing, and keeping Roger's direct sightline from (-3.20, -7.50) to Glen at (-6.85, -7.60) 100% unobstructed.
    const BREAK_FALLBACK = {
      stage: [-6.85, -7.60],
      player: [-3.20, -7.50],
      dale: [-2.05, -6.30],
      // [who, x, z, holdsCoffee, idlePose, yawOffset, seatOpts]
      // seatOpts (when seated on a blue Break Room chair): { seatY, yaw, atTable: true }
      crowd: [
        // Left flank (staggered standing cluster + 1 worker seated cleanly backed off from South break table edge)
        ["extra_d", -6.22, -6.58, false, "clasped",       0.14],
        ["extra_e", -4.13, -4.58, false, "relaxed",       0.0,  { seatY: 0.455, yaw: Math.PI, atTable: true }],
        ["extra_b", -5.05, -6.80, false, "relaxed",       0.16],
        ["marek",   -4.72, -6.02, true,  "relaxed",      -0.10],
        ["extra_g", -4.08, -6.72, false, "hands_on_hips", 0.18],
        // Right flank (standing cluster + 2 workers seated cleanly backed off from North break table edge)
        ["extra_a", -6.18, -8.56, false, "crossed",      -0.16],
        ["extra_f", -5.03, -10.02, true, "relaxed",       0.0,  { seatY: 0.455, yaw: 0, atTable: true }],
        ["hector",  -5.38, -8.28, false, "hip_rest",     -0.14],
        ["extra_c", -4.35, -8.22, false, "relaxed",       0.15],
        // Peripheral & doorway coworkers + second North table seated worker
        ["stan",    -3.42, -8.62, false, "crossed",      -0.18],
        ["devon",   -2.42, -7.88, false, "hip_rest",      0.10],
        ["extra_h", -4.07, -10.02, false, "relaxed",      0.0,  { seatY: 0.455, yaw: 0, atTable: true }]
      ]
    };
    function breakRoomStageSpot() {
      if (node("plant_entrance_allhands_stage")) return wp("plant_entrance_allhands_stage").setY(0);
      if (space && space.real) return toSpaceWorld(BREAK_FALLBACK.stage[0], BREAK_FALLBACK.stage[1], 0);
      return wp("plant_entrance_spawn").add(new THREE.Vector3(1.2, 0, 0)).setY(0);
    }
    function breakRoomPlayerSpot() {
      if (node("plant_entrance_allhands_player")) return wp("plant_entrance_allhands_player").setY(0);
      if (space && space.real) return toSpaceWorld(BREAK_FALLBACK.player[0], BREAK_FALLBACK.player[1], 0);
      if (node("plant_entrance_break_room_door")) return wp("plant_entrance_break_room_door").setY(0);
      return wp("plant_entrance_spawn").setY(0);
    }
    function breakRoomDaleSpot(S) {
      if (node("plant_entrance_allhands_dale")) return wp("plant_entrance_allhands_dale").setY(0);
      if (space && space.real) return toSpaceWorld(BREAK_FALLBACK.dale[0], BREAK_FALLBACK.dale[1], 0);
      return S.clone().add(new THREE.Vector3(3.2, 0, -0.5)).setY(0);
    }
    function buildBreakRoomAllHands(props) {
      const S = breakRoomStageSpot();
      local.stage = S;
      local.people = {};
      const spots = [];
      BREAK_FALLBACK.crowd.forEach(function (c, idx) {
        let at;
        if (space && space.real) at = toSpaceWorld(c[1], c[2], 0);
        else {
          const mk = "plant_entrance_allhands_crowd_" + idx;
          at = node(mk) ? wp(mk).setY(0) : S.clone().add(new THREE.Vector3(1.2 + (idx % 5) * 0.65, 0, (idx < 6 ? -0.9 - (idx % 2) * 0.6 : 0.9 + (idx % 2) * 0.6))).setY(0);
        }
        spots.push({ who: c[0], at: at, coffee: !!c[3], idlePose: c[4] || null, yawOffset: c[5] || 0, seatOpts: (space && space.real) ? (c[6] || null) : null });
      });
      const mid = new THREE.Vector3();
      spots.forEach(function (s) { mid.add(s.at); });
      if (spots.length) mid.divideScalar(spots.length);
      // Glen stands directly on the break room floor (y = 0, no wooden pallets needed indoors).
      const glen = figure(props, "glen", new THREE.Vector3(S.x, 0, S.z), Math.atan2(mid.x - S.x, mid.z - S.z));
      glen.userData.center = mid.clone().setY(1.6);
      local.people.glen = glen;
      spots.forEach(function (s) {
        const seat = s.seatOpts;
        const yaw = seat ? seat.yaw : Math.atan2(S.x - s.at.x, S.z - s.at.z) + (s.yawOffset || 0);
        const init = {
          faceYaw: yaw,
          lookAt: glen,
          isAllHandsCrowd: true,
          holdsCoffee: !!s.coffee,
          idlePose: s.idlePose || undefined
        };
        if (seat) {
          init.seatY = seat.seatY;
          init.seatedAtTable = !!seat.atTable;
        }
        const g = figure(props, s.who, s.at, yaw, init);
        if (seat && g.userData.body) sitDown(g);
        local.people[s.who] = g;
      });
      // Choreograph uneasy side-glances specifically between Hector, Stan, Marek, and adjacent flank coworkers.
      [["hector", "stan"], ["stan", "hector"], ["marek", "hector"], ["extra_d", "extra_e"], ["extra_e", "extra_b"], ["extra_b", "marek"], ["extra_g", "extra_b"], ["extra_a", "extra_f"], ["extra_f", "hector"], ["extra_c", "stan"], ["devon", "stan"], ["extra_h", "devon"]].forEach(function (pair) {
        const a = local.people[pair[0]], b2 = local.people[pair[1]];
        if (a && b2) a.userData.glancePeer = b2;
      });
      local.allHandsTension = 0;
      local.allHandsTensionTarget = 0;
      local.allHandsFreezeAt = undefined;
      const daleAt = breakRoomDaleSpot(S);
      const daleYaw = Math.atan2(S.x - daleAt.x, S.z - daleAt.z);
      const dale = figure(props, "dale", daleAt, daleYaw);
      dale.userData.faceYaw = daleYaw;
      dale.userData.lookAt = glen;
      local.dale = dale;
      local.people.dale = dale;
    }
    function startSpeech() {
      chain(["v_ah_mgr_morning", 0.4, "v_ah_mgr_year", 0.4, "v_ah_mgr_leaner", 0.5, "v_ah_mgr_staffing", 0.6, "v_ah_mgr_thanks", 1.0,
        "v_ah_marek", 0.5, "v_ah_hector", 0.3, "v_ah_stan", 0.8, "p_ah_who", 0.6], daleComesOver);
    }

    let clockText = "05:41";
    let clockFlashSeq = 0;
    const clockTex = K.canvasTex(256, 96, function () {});
    function drawClock(overrideText, flash) {
      const g = clockTex.image.getContext("2d");
      g.fillStyle = flash ? "#13301c" : "#0b1410"; g.fillRect(0, 0, 256, 96);
      if (flash) { g.strokeStyle = "#8dffaa"; g.lineWidth = 5; g.strokeRect(4, 4, 248, 88); }
      g.fillStyle = flash ? "#c4ffd2" : "#7dff9a"; g.font = "bold 44px monospace"; g.textAlign = "center"; g.textBaseline = "middle";
      g.fillText(overrideText || clockText, 128, 50); clockTex.needsUpdate = true;
    }
    function flashClock(label) {
      if (local.clocking) return;
      const seq = ++clockFlashSeq;
      drawClock(label, true);
      after(1.3, function () {
        if (seq === clockFlashSeq && !local.clocking) drawClock();
      });
    }
    // Drawn at 4x native print size with anisotropic filtering so it stays tack-sharp in the close-up (PR20).
    const flyerTex = K.canvasTex(1024, 1360, function (g) {
      const w = 256, h = 340; g.scale(4, 4);
      g.fillStyle = "#f4f1e6"; g.fillRect(0, 0, w, h); g.fillStyle = "#222"; g.textAlign = "center";
      g.font = "bold 28px sans-serif"; g.fillText("ALL-HANDS", w / 2, 60); g.fillText("MEETING", w / 2, 94);
      g.font = "20px sans-serif"; g.fillText("Friday, 9:00 AM", w / 2, 150); g.fillText("Break room", w / 2, 180);
      g.font = "16px sans-serif"; g.fillText("Attendance required", w / 2, 250); g.fillText("Management", w / 2, 300);
    });
    flyerTex.anisotropy = 8;
    // Stamped cold-rolled steel L-bracket (150 x 86 x 72 mm, 4 mm sheet) with punched bolt holes, return lip, and side gussets.
    const bracketGeo = (function () {
      const parts = [];
      const addPart = function (g) { parts.push(g.index ? g.toNonIndexed() : g); };
      // Horizontal base flange with two punched mounting holes.
      const base = new THREE.Shape();
      base.moveTo(-0.075, -0.043); base.lineTo(0.075, -0.043); base.lineTo(0.075, 0.043); base.lineTo(-0.075, 0.043); base.closePath();
      [-0.022, 0.022].forEach(function (hz) { const h = new THREE.Path(); h.absarc(0.022, hz, 0.0085, 0, Math.PI * 2, true); base.holes.push(h); });
      const baseG = new THREE.ExtrudeGeometry(base, { depth: 0.004, bevelEnabled: true, bevelThickness: 0.0008, bevelSize: 0.0008, bevelSegments: 1 });
      baseG.rotateX(Math.PI / 2); baseG.translate(0, 0.0048, 0);
      addPart(baseG);
      // Vertical mounting flange with tapered top shoulders and a punched center bolt hole.
      const vert = new THREE.Shape();
      vert.moveTo(-0.043, 0); vert.lineTo(0.043, 0); vert.lineTo(0.043, 0.056); vert.lineTo(0.028, 0.072); vert.lineTo(-0.028, 0.072); vert.lineTo(-0.043, 0.056); vert.closePath();
      const vh = new THREE.Path(); vh.absarc(0, 0.042, 0.0105, 0, Math.PI * 2, true); vert.holes.push(vh);
      const vertG = new THREE.ExtrudeGeometry(vert, { depth: 0.004, bevelEnabled: true, bevelThickness: 0.0008, bevelSize: 0.0008, bevelSegments: 1 });
      vertG.rotateY(Math.PI / 2); vertG.translate(-0.075, 0.001, 0);
      addPart(vertG);
      // Front rolled stiffening lip.
      const lipG = new THREE.BoxGeometry(0.004, 0.013, 0.086); lipG.translate(0.073, 0.0075, 0); addPart(lipG);
      // Triangular stamped side stiffening gussets at the L-bend.
      const gus = new THREE.Shape(); gus.moveTo(0, 0); gus.lineTo(0.036, 0); gus.lineTo(0, 0.034); gus.closePath();
      [-0.0415, 0.0385].forEach(function (gz) {
        const gg = new THREE.ExtrudeGeometry(gus, { depth: 0.003, bevelEnabled: false });
        gg.translate(-0.071, 0.004, gz);
        addPart(gg);
      });
      let n = 0;
      parts.forEach(function (g) { n += g.attributes.position.count; });
      const pos = new Float32Array(n * 3), nrm = new Float32Array(n * 3), uv = new Float32Array(n * 2);
      let o = 0;
      parts.forEach(function (g) {
        const c = g.attributes.position.count;
        pos.set(g.attributes.position.array, o * 3);
        nrm.set(g.attributes.normal.array, o * 3);
        if (g.attributes.uv) uv.set(g.attributes.uv.array, o * 2);
        o += c;
        g.dispose();
      });
      const out = new THREE.BufferGeometry();
      out.setAttribute("position", new THREE.BufferAttribute(pos, 3));
      out.setAttribute("normal", new THREE.BufferAttribute(nrm, 3));
      out.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
      return own(out);
    })();
    const bracketTex = K.canvasTex(128, 128, function (g, w, h) {
      g.fillStyle = "#b4bac0"; g.fillRect(0, 0, w, h);
      for (let y = 0; y < h; y++) {
        const v = 172 + Math.round(Math.sin(y * 1.9) * 8 + Math.cos(y * 4.7) * 5);
        g.fillStyle = "rgb(" + v + "," + (v + 3) + "," + (v + 6) + ")";
        g.fillRect(0, y, w, 1);
      }
    });
    const bracketMat = mat({ color: 0xffffff, map: bracketTex, bumpMap: bracketTex, bumpScale: 0.0004, metalness: 0.62, roughness: 0.46 });

    // ---------- Press 4 physical shift builders (chute, movable parts box, pallet jack, staging bay, 9:00 wall clock) ----------
    // Realistic stamped-part settle variance: crisp organic +-1.8 cm lateral jitter and +-4.0 deg yaw jitter
    // with alternating parity so consecutive brackets never align into a rigid laser-straight column.
    function partVariation(seed) {
      const s = (seed || 0) + 1;
      const h1 = Math.sin(s * 12.9898 + 1.3) * 43758.5453;
      const h2 = Math.sin(s * 78.233 + 4.7) * 43758.5453;
      const h3 = Math.sin(s * 39.425 + 9.1) * 43758.5453;
      const u1 = h1 - Math.floor(h1);
      const u2 = h2 - Math.floor(h2);
      const r3 = (h3 - Math.floor(h3)) * 2 - 1;
      const latSign = (s % 2 === 0 ? 1 : -1) * (u1 < 0.18 ? -1 : 1);
      const yawSign = ((s + 1) % 3 === 0 ? -1 : 1) * (u2 < 0.35 ? -1 : 1);
      const latMag = 0.008 + 0.010 * u1; // 0.8..1.8 cm organic lateral offset
      const yawMag = 0.032 + 0.038 * u2; // 1.8..4.0 deg organic yaw jitter
      return {
        lat: latSign * latMag,
        yaw: yawSign * yawMag,
        gap: r3 * 0.036
      };
    }

    function placeBracketOnBelt(item) {
      const e = local.convEnd, d = local.convDir, sd = local.convSide;
      item.mesh.position.set(
        e.x + d.x * item.s + sd.x * item.lat,
        e.y - 0.009,
        e.z + d.z * item.s + sd.z * item.lat
      );
      item.mesh.rotation.order = "YXZ";
      item.mesh.rotation.set(0, local.convBaseYaw + item.yaw, 0);
    }

    function spawnBeltBracket(props, sPos, seed) {
      const v = partVariation(seed !== undefined ? seed : local.partSeed++);
      const b = mesh(bracketGeo.clone(), bracketMat, props);
      const item = { mesh: b, s: sPos, lat: v.lat, yaw: v.yaw, gap: v.gap };
      placeBracketOnBelt(item);
      return item;
    }

    function buildDischargeChute(props, dieExit, beltEntry) {
      const grp = new THREE.Group();
      grp.name = "prologue_press_4_chute";
      props.add(grp);

      const span = beltEntry.clone().sub(dieExit);
      const len = span.length();
      const fwd = span.clone().normalize();
      const right = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), fwd).normalize();
      const normal = new THREE.Vector3().crossVectors(fwd, right).normalize();
      const basis = new THREE.Matrix4().makeBasis(right, normal, fwd);

      const ramp = new THREE.Group();
      ramp.position.copy(dieExit).addScaledVector(span, 0.5);
      ramp.quaternion.setFromRotationMatrix(basis);
      grp.add(ramp);

      const chuteTex = K.canvasTex(128, 128, function (g, w, h) {
        g.fillStyle = "#56606a"; g.fillRect(0, 0, w, h);
        for (let x = 0; x < w; x++) {
          const v = 82 + Math.round(Math.sin(x * 1.4) * 6 + Math.cos(x * 3.9) * 4);
          g.fillStyle = "rgb(" + v + "," + (v + 3) + "," + (v + 6) + ")";
          g.fillRect(x, 0, 1, h);
        }
      });
      const chuteSteel = mat({ color: 0xffffff, map: chuteTex, metalness: 0.58, roughness: 0.48 });
      const railSteel = mat({ color: 0x3b444e, metalness: 0.62, roughness: 0.46 });
      const frameDark = mat({ color: 0x2c3238, metalness: 0.55, roughness: 0.52 });

      // Main brushed-steel slide pan (top sliding surface sits at local y = 0).
      const pan = mesh(new THREE.BoxGeometry(0.44, 0.016, len + 0.14), chuteSteel, ramp);
      pan.position.set(0, -0.008, 0);
      // Twin low side guide rails to funnel brackets cleanly onto the belt.
      [-0.228, 0.228].forEach(function (rx) {
        const rail = mesh(new THREE.BoxGeometry(0.018, 0.088, len + 0.14), railSteel, ramp);
        rail.position.set(rx, 0.036, 0);
      });
      // Underside stiffener channel.
      const rib = mesh(new THREE.BoxGeometry(0.38, 0.032, len * 0.84), frameDark, ramp);
      rib.position.set(0, -0.028, 0);
      // Tapered belt transition nose lip.
      const lip = mesh(new THREE.BoxGeometry(0.42, 0.008, 0.12), chuteSteel, ramp);
      lip.position.set(0, -0.003, len * 0.5 + 0.09);

      // Floor support legs anchoring the chute near the conveyor frame so nothing floats.
      const legAnchor = dieExit.clone().lerp(beltEntry, 0.72);
      const legH = Math.max(0.2, legAnchor.y - 0.03);
      [-0.19, 0.19].forEach(function (off) {
        const lx = legAnchor.x + right.x * off;
        const lz = legAnchor.z + right.z * off;
        const leg = mesh(new THREE.BoxGeometry(0.04, legH, 0.04), frameDark, grp);
        leg.position.set(lx, legH * 0.5, lz);
        const foot = mesh(new THREE.BoxGeometry(0.10, 0.016, 0.10), frameDark, grp);
        foot.position.set(lx, 0.008, lz);
      });
      return grp;
    }

    function ejectPartFromPress() {
      if (!space || space.id !== "plant_floor" || !local.dieExit || !local.beltEntry) return false;
      const conv = local.conveyor || [];
      const chute = local.chuteParts || [];
      if (conv.length > 0 && conv[0].s < local.beltStartS + BELT_MIN_GAP) return false;
      for (let i = 0; i < chute.length; i++) {
        if (chute[i].t < chute[i].dur * 0.6) return false;
      }
      const v = partVariation(local.partSeed++);
      const b = mesh(bracketGeo.clone(), bracketMat, space.props);
      b.position.copy(local.dieExit).addScaledVector(local.convSide, v.lat);
      const hDist = Math.hypot(local.beltEntry.x - local.dieExit.x, local.beltEntry.z - local.dieExit.z);
      const slope = Math.atan2(local.dieExit.y - local.beltEntry.y, Math.max(0.1, hDist));
      b.rotation.order = "YXZ";
      b.rotation.set(0, local.convBaseYaw + v.yaw, -slope);
      local.chuteParts.push({ mesh: b, t: 0, dur: CHUTE_SLIDE_SEC, lat: v.lat, yaw: v.yaw, gap: v.gap, slope: slope });
      return true;
    }

    function buildPartsBox(props, atPos) {
      const grp = new THREE.Group();
      grp.name = "prologue_parts_box";
      grp.position.set(atPos.x, 0, atPos.z);
      props.add(grp);

      const wallMat = mat({ color: 0x586672, metalness: 0.44, roughness: 0.56 });
      const ribMat = mat({ color: 0x4b5864, metalness: 0.48, roughness: 0.52 });
      const innerMat = mat({ color: 0x3b444d, metalness: 0.52, roughness: 0.58 });
      const skidMat = mat({ color: 0x2b3036, metalness: 0.60, roughness: 0.50 });

      const w = 0.90, d = 1.20, h = 0.82, yFloor = 0.14;
      // Outer fork-channel steel runners & corner skids (clear 0.62 m center channel for 0.54 m pallet jack forks).
      [-0.38, 0.38].forEach(function (sx) {
        mesh(new THREE.BoxGeometry(0.12, yFloor, d - 0.06), skidMat, grp).position.set(sx, yFloor * 0.5, 0);
      });
      // Solid steel bottom deck (underside at y = 0.13 m so raised forks at y = 0.215 m lift skids cleanly 8.5 cm).
      mesh(new THREE.BoxGeometry(w, 0.024, d), innerMat, grp).position.set(0, 0.142, 0);

      // Four corrugated industrial walls from y = 0.15 to y = 0.82.
      const wallH = h - 0.15, wallCY = 0.15 + wallH * 0.5, wallT = 0.032;
      mesh(new THREE.BoxGeometry(wallT, wallH, d), wallMat, grp).position.set(-w * 0.5 + wallT * 0.5, wallCY, 0);
      mesh(new THREE.BoxGeometry(wallT, wallH, d), wallMat, grp).position.set(w * 0.5 - wallT * 0.5, wallCY, 0);
      mesh(new THREE.BoxGeometry(w - wallT * 2, wallH, wallT), wallMat, grp).position.set(0, wallCY, -d * 0.5 + wallT * 0.5);
      mesh(new THREE.BoxGeometry(w - wallT * 2, wallH, wallT), wallMat, grp).position.set(0, wallCY, d * 0.5 - wallT * 0.5);

      // Exterior vertical corrugation ribs for industrial silhouette.
      for (let i = -2; i <= 2; i++) {
        const rz = i * 0.22;
        mesh(new THREE.BoxGeometry(0.018, wallH - 0.06, 0.045), ribMat, grp).position.set(-w * 0.5 - 0.006, wallCY, rz);
        mesh(new THREE.BoxGeometry(0.018, wallH - 0.06, 0.045), ribMat, grp).position.set(w * 0.5 + 0.006, wallCY, rz);
      }
      for (let i = -1; i <= 1; i++) {
        const rx = i * 0.24;
        mesh(new THREE.BoxGeometry(0.045, wallH - 0.06, 0.018), ribMat, grp).position.set(rx, wallCY, -d * 0.5 - 0.006);
        mesh(new THREE.BoxGeometry(0.045, wallH - 0.06, 0.018), ribMat, grp).position.set(rx, wallCY, d * 0.5 + 0.006);
      }

      // Rolled top steel lip rim around all four edges.
      mesh(new THREE.BoxGeometry(0.048, 0.036, d + 0.02), ribMat, grp).position.set(-w * 0.5 + 0.018, h, 0);
      mesh(new THREE.BoxGeometry(0.048, 0.036, d + 0.02), ribMat, grp).position.set(w * 0.5 - 0.018, h, 0);
      mesh(new THREE.BoxGeometry(w + 0.02, 0.036, 0.048), ribMat, grp).position.set(0, h, -d * 0.5 + 0.018);
      mesh(new THREE.BoxGeometry(w + 0.02, 0.036, 0.048), ribMat, grp).position.set(0, h, d * 0.5 - 0.018);

      // Starter bed of shift brackets nested inside the tub so the player's 5 brackets top it off visibly.
      const bed = mesh(new THREE.BoxGeometry(w - 0.12, 0.30, d - 0.14), innerMat, grp);
      bed.position.set(0, 0.31, 0);
      for (let i = 0; i < 18; i++) {
        const bx = -0.29 + (i % 3) * 0.29 + (((i * 19) % 5) - 2) * 0.018;
        const bz = -0.44 + Math.floor(i / 3) * 0.175 + (((i * 13) % 5) - 2) * 0.018;
        const sb = mesh(bracketGeo.clone(), bracketMat, grp);
        sb.position.set(bx, 0.465 + (i % 3) * 0.022, bz);
        sb.rotation.set(((i % 3) - 1) * 0.16, i * 0.88, ((i % 2) ? 0.22 : -0.18));
      }
      return grp;
    }

    function buildPalletJack(props, parkPos, parkYaw) {
      const grp = new THREE.Group();
      grp.name = "prologue_pallet_jack";
      grp.position.set(parkPos.x, 0, parkPos.z);
      grp.rotation.y = parkYaw || 0;
      props.add(grp);

      const yellowMat = mat({ color: 0xeab018, metalness: 0.28, roughness: 0.36 });
      const darkSteelMat = mat({ color: 0x262a2e, metalness: 0.58, roughness: 0.50 });
      const redPumpMat = mat({ color: 0xc2281e, metalness: 0.34, roughness: 0.34 });
      const chromeMat = mat({ color: 0xdce2e8, metalness: 0.90, roughness: 0.16 });
      const rubberMat = mat({ color: 0x1a1d21, metalness: 0.05, roughness: 0.86 });

      const capTex = K.canvasTex(256, 96, function (g, w, h) {
        g.fillStyle = "#1a1d21"; g.fillRect(0, 0, w, h);
        g.strokeStyle = "#eab018"; g.lineWidth = 6; g.strokeRect(4, 4, w - 8, h - 8);
        g.fillStyle = "#f4c830"; g.font = "bold 36px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
        g.fillText("4500 LB", w / 2, h * 0.42);
        g.fillStyle = "#d8dce2"; g.font = "600 18px sans-serif";
        g.fillText("HAND LIFT", w / 2, h * 0.78);
      });
      const capMat = mat({ color: 0xffffff, map: capTex, roughness: 0.45, metalness: 0.1 });

      // Lifting fork assembly (animates vertically y: 0 -> +0.13 m).
      const forks = new THREE.Group();
      forks.name = "prologue_pallet_jack_forks";
      grp.add(forks);
      local.jackForks = forks;

      // Twin tapered yellow steel forks extending forward along -Z (0.54 m outside-to-outside, 1.24 m clear span
      // so the carried 1.20 m parts box rides at z = -0.86 cleanly ahead of headboard z = -0.17 and handle z = +0.08).
      [-0.19, 0.19].forEach(function (fx) {
        mesh(new THREE.BoxGeometry(0.16, 0.055, 1.24), yellowMat, forks).position.set(fx, 0.0575, -0.79);
        // Tapered rounded fork tips.
        const tip = mesh(new THREE.BoxGeometry(0.145, 0.036, 0.08), yellowMat, forks);
        tip.position.set(fx, 0.048, -1.43);
        tip.rotation.x = 0.22;
        // Front tandem polyurethane load rollers under each fork tip.
        const roller = mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.075, 14), rubberMat, forks);
        roller.rotation.z = Math.PI / 2;
        roller.position.set(fx, 0.032, -1.30);
        // Gusset plate tying fork to rear headboard.
        const gus = mesh(new THREE.BoxGeometry(0.024, 0.16, 0.14), yellowMat, forks);
        gus.position.set(fx, 0.14, -0.23);
      });
      // Vertical rear fork headboard & capacity plate.
      mesh(new THREE.BoxGeometry(0.56, 0.42, 0.048), yellowMat, forks).position.set(0, 0.26, -0.17);
      mesh(new THREE.BoxGeometry(0.56, 0.05, 0.055), darkSteelMat, forks).position.set(0, 0.48, -0.17);
      const plate = mesh(new THREE.PlaneGeometry(0.32, 0.12), capMat, forks);
      plate.position.set(0, 0.34, -0.144);

      // Grounded hydraulic pump block, red cylinder, chrome piston, and twin rear swivel steer wheels.
      mesh(new THREE.BoxGeometry(0.20, 0.24, 0.18), darkSteelMat, grp).position.set(0, 0.18, 0.02);
      mesh(new THREE.CylinderGeometry(0.044, 0.048, 0.25, 16), redPumpMat, grp).position.set(0, 0.29, -0.01);
      mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.18, 12), chromeMat, grp).position.set(0, 0.42, -0.01);
      const steerAxle = mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.28, 12), darkSteelMat, grp);
      steerAxle.rotation.z = Math.PI / 2;
      steerAxle.position.set(0, 0.085, 0.04);
      [-0.11, 0.11].forEach(function (wx) {
        const wheel = mesh(new THREE.CylinderGeometry(0.085, 0.085, 0.052, 18), rubberMat, grp);
        wheel.rotation.z = Math.PI / 2;
        wheel.position.set(wx, 0.085, 0.04);
        const hub = mesh(new THREE.CylinderGeometry(0.036, 0.036, 0.058, 12), darkSteelMat, grp);
        hub.rotation.z = Math.PI / 2;
        hub.position.set(wx, 0.085, 0.04);
      });

      // Pivoting drawbar / T-loop handle (pumps during hydraulic lift and tilts toward Roger while driving).
      const handle = new THREE.Group();
      handle.name = "prologue_pallet_jack_handle";
      handle.position.set(0, 0.30, 0.08);
      handle.rotation.x = 0.14;
      grp.add(handle);
      local.jackHandle = handle;

      // Twin lower yoke arms meeting the tubular drawbar stem.
      [-0.062, 0.062].forEach(function (hx) {
        const arm = mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.22, 10), darkSteelMat, handle);
        arm.position.set(hx * 0.65, 0.10, 0);
        arm.rotation.z = hx > 0 ? 0.28 : -0.28;
      });
      mesh(new THREE.CylinderGeometry(0.019, 0.021, 0.72, 12), yellowMat, handle).position.set(0, 0.54, 0);
      // Ergonomic D-loop black rubberized top handle + red release trigger lever.
      mesh(new THREE.BoxGeometry(0.28, 0.032, 0.032), rubberMat, handle).position.set(0, 1.02, 0);
      [-0.125, 0.125].forEach(function (sx) {
        const side = mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.16, 10), rubberMat, handle);
        side.position.set(sx * 0.78, 0.94, 0);
        side.rotation.z = sx > 0 ? -0.34 : 0.34;
      });
      mesh(new THREE.BoxGeometry(0.14, 0.024, 0.022), redPumpMat, handle).position.set(0, 0.96, 0);

      return grp;
    }

    function buildStagingBay(props, stagingPos, drawDecal) {
      const grp = new THREE.Group();
      grp.name = "prologue_staging_bay";
      grp.position.set(stagingPos.x, 0, stagingPos.z);
      props.add(grp);

      if (drawDecal) {
        const bayTex = K.canvasTex(512, 512, function (g, w, h) {
          g.clearRect(0, 0, w, h);
          // Translucent concrete bay wash + crisp painted yellow industrial staging perimeter.
          g.fillStyle = "rgba(28, 32, 36, 0.24)";
          g.fillRect(14, 14, w - 28, h - 28);
          g.strokeStyle = "#e6b41c";
          g.lineWidth = 22;
          g.strokeRect(20, 20, w - 40, h - 40);
          // Diagonal hazard corner chevrons along front & back bands.
          g.save();
          g.beginPath(); g.rect(32, 32, w - 64, 34); g.rect(32, h - 66, w - 64, 34); g.clip();
          g.fillStyle = "#e6b41c";
          for (let x = -h; x < w + h; x += 48) {
            g.beginPath();
            g.moveTo(x, 0); g.lineTo(x + 24, 0); g.lineTo(x - 10, h); g.lineTo(x - 34, h);
            g.closePath(); g.fill();
          }
          g.restore();
          // Bold stenciled floor text.
          g.fillStyle = "#f2c629";
          g.textAlign = "center"; g.textBaseline = "middle";
          g.font = "bold 62px sans-serif";
          g.fillText("STAGING", w / 2, 108);
          g.font = "bold 36px sans-serif";
          g.fillText("LINE 4 OUT", w / 2, h - 106);
        });
        const decalMat = mat({
          color: 0xffffff, map: bayTex, transparent: true, roughness: 0.9, metalness: 0.0,
          polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4
        });
        const decal = mesh(new THREE.PlaneGeometry(2.3, 2.3), decalMat, grp);
        decal.rotation.x = -Math.PI / 2;
        decal.position.y = 0.012;
        decal.castShadow = false;
      }

      // Weathered wooden shipping pallet (1.24 x 1.04 x 0.14 m) waiting for the parts box.
      const woodMat = mat({ color: 0x98784e, roughness: 0.92, metalness: 0.02 });
      const woodDarkMat = mat({ color: 0x7e623d, roughness: 0.94, metalness: 0.02 });
      [-0.48, 0, 0.48].forEach(function (bz) {
        mesh(new THREE.BoxGeometry(1.04, 0.02, 0.12), woodDarkMat, grp).position.set(0, 0.01, bz);
      });
      [-0.46, 0, 0.46].forEach(function (sx) {
        mesh(new THREE.BoxGeometry(0.042, 0.10, 1.24), woodDarkMat, grp).position.set(sx, 0.07, 0);
      });
      for (let i = 0; i < 7; i++) {
        const dz = -0.54 + i * 0.18;
        mesh(new THREE.BoxGeometry(1.04, 0.022, 0.13), i % 2 === 0 ? woodMat : woodDarkMat, grp).position.set(0, 0.13, dz);
      }

      // Upright industrial yellow-and-black steel STAGING stanchion sign on the far west corner of the bay
      // so Roger can spot the drop-off bay from 25+ meters down the main plant aisle.
      const postMat = mat({ color: 0xeab018, metalness: 0.32, roughness: 0.40 });
      const baseMat = mat({ color: 0x22262b, metalness: 0.55, roughness: 0.52 });
      const signTex = K.canvasTex(256, 128, function (g, w, h) {
        g.fillStyle = "#181c20"; g.fillRect(0, 0, w, h);
        g.strokeStyle = "#eab018"; g.lineWidth = 8; g.strokeRect(5, 5, w - 10, h - 10);
        g.fillStyle = "#eab018"; g.fillRect(10, 10, w - 20, 42);
        g.fillStyle = "#14171a"; g.font = "bold 28px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
        g.fillText("STAGING", w / 2, 32);
        g.fillStyle = "#f2efe6"; g.font = "bold 22px sans-serif";
        g.fillText("SHIPPING BAY", w / 2, 86);
      });
      signTex.anisotropy = 4;
      const signMat = mat({ color: 0xffffff, map: signTex, roughness: 0.42, metalness: 0.08 });
      const postX = -1.02, postZ = -1.02;
      mesh(new THREE.CylinderGeometry(0.16, 0.18, 0.04, 16), baseMat, grp).position.set(postX, 0.02, postZ);
      mesh(new THREE.CylinderGeometry(0.032, 0.032, 1.43, 12), postMat, grp).position.set(postX, 0.735, postZ);
      const signBoard = mesh(new THREE.BoxGeometry(0.036, 0.34, 0.68), baseMat, grp);
      signBoard.position.set(postX, 1.62, postZ);
      const signFaceE = mesh(new THREE.PlaneGeometry(0.64, 0.30), signMat, grp);
      signFaceE.rotation.y = Math.PI / 2;
      signFaceE.position.set(postX + 0.021, 1.62, postZ);
      const signFaceW = mesh(new THREE.PlaneGeometry(0.64, 0.30), signMat, grp);
      signFaceW.rotation.y = -Math.PI / 2;
      signFaceW.position.set(postX - 0.021, 1.62, postZ);

      return grp;
    }

    function buildWallClock(props, clockPos, clockYaw, opts) {
      const overlay = !!(opts && opts.overlay);
      const rDial = (opts && opts.radius) || 0.405;
      const scaleK = rDial / 0.405;
      const grp = new THREE.Group();
      grp.name = "prologue_wall_clock";
      grp.position.copy(clockPos);
      grp.rotation.y = clockYaw;
      props.add(grp);

      const bezelMat = mat({ color: 0x1b1f24, metalness: 0.62, roughness: 0.38 });
      const handMat = mat({ color: 0x121417, metalness: 0.35, roughness: 0.42 });
      const secMat = mat({ color: 0xc8241b, metalness: 0.25, roughness: 0.38 });
      const brassMat = mat({ color: 0xc8a24a, metalness: 0.85, roughness: 0.25 });

      const dialTex = K.canvasTex(512, 512, function (g, w, h) {
        const cx = w / 2, cy = h / 2, r = w * 0.48;
        const bg = g.createRadialGradient(cx, cy, r * 0.15, cx, cy, r);
        bg.addColorStop(0, "#f6f4ec");
        bg.addColorStop(0.84, "#eae6da");
        bg.addColorStop(1, "#cbccc4");
        g.fillStyle = bg;
        g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.fill();

        // Outer crisp track ring + 60 minute ticks.
        g.strokeStyle = "#181b1f";
        for (let m = 0; m < 60; m++) {
          const a = (m / 60) * Math.PI * 2 - Math.PI / 2;
          const isHr = m % 5 === 0;
          const r0 = r * (isHr ? 0.83 : 0.89);
          const r1 = r * 0.945;
          g.lineWidth = isHr ? 7 : 2.5;
          g.beginPath();
          g.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0);
          g.lineTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1);
          g.stroke();
        }
        // Bold black industrial numerals 1 to 12.
        g.fillStyle = "#14171a";
        g.font = "bold 54px sans-serif";
        g.textAlign = "center";
        g.textBaseline = "middle";
        for (let hr = 1; hr <= 12; hr++) {
          const a = (hr / 12) * Math.PI * 2 - Math.PI / 2;
          const nr = r * 0.69;
          g.fillText(String(hr), cx + Math.cos(a) * nr, cy + Math.sin(a) * nr + 2);
        }
        // Plant brand stamps.
        g.fillStyle = "#3a4048";
        g.font = "bold 18px sans-serif";
        g.fillText("HALVORSEN", cx, cy - r * 0.30);
        g.font = "600 15px sans-serif";
        g.fillText("DETROIT", cx, cy + r * 0.34);
      });
      dialTex.anisotropy = 8;

      const zDial = overlay ? 0.0 : 0.086;
      if (!overlay) {
        // Heavy circular matte-black steel case + raised front rim scaled to dial radius.
        const body = mesh(new THREE.CylinderGeometry(rDial + 0.025, rDial + 0.035, 0.085, 36), bezelMat, grp);
        body.rotation.x = Math.PI / 2;
        body.position.set(0, 0, 0.042);
        const rim = mesh(new THREE.TorusGeometry(rDial + 0.020, 0.022, 12, 36), bezelMat, grp);
        rim.position.set(0, 0, 0.085);
      } else {
        // Seamless dark-steel trim lip bridging the overlay face back into the GLB spun-steel bezel.
        const sleeve = mesh(new THREE.CylinderGeometry(rDial + 0.014, rDial + 0.014, 0.026, 36, 1, true), bezelMat, grp);
        sleeve.rotation.x = Math.PI / 2;
        sleeve.position.set(0, 0, -0.013);
        sleeve.castShadow = false;
        const rim = mesh(new THREE.TorusGeometry(rDial + 0.008, 0.011, 10, 36), bezelMat, grp);
        rim.position.set(0, 0, 0.004);
        rim.castShadow = false;
      }

      // Crisp self-lit white enamel dial facing local +Z.
      const dialMat = mat({
        color: 0xffffff, map: dialTex,
        emissive: 0xffffff, emissiveMap: dialTex, emissiveIntensity: 0.22,
        roughness: 0.48, metalness: 0.02
      });
      const face = mesh(new THREE.CircleGeometry(rDial, 36), dialMat, grp);
      face.name = "prologue_wall_clock_face";
      face.position.set(0, 0, zDial);
      face.castShadow = false;
      local.wallClockFace = face;

      // Pivoted hands strictly separated along local +Z so the red second hand sits +0.0025 m proud of the minute
      // hand front face (never Z-fighting at 12:00).
      const hourPivot = new THREE.Group();
      hourPivot.name = "prologue_wall_clock_hour";
      hourPivot.position.set(0, 0, zDial + 0.004);
      grp.add(hourPivot);
      const hourHand = mesh(new THREE.BoxGeometry(0.026 * scaleK, 0.23 * scaleK, 0.004), handMat, hourPivot);
      hourHand.position.set(0, 0.088 * scaleK, 0);
      hourHand.castShadow = false;
      local.wallClockHourPivot = hourPivot;

      const minPivot = new THREE.Group();
      minPivot.name = "prologue_wall_clock_min";
      minPivot.position.set(0, 0, zDial + 0.009);
      grp.add(minPivot);
      const minHand = mesh(new THREE.BoxGeometry(0.017 * scaleK, 0.32 * scaleK, 0.004), handMat, minPivot);
      minHand.position.set(0, 0.125 * scaleK, 0);
      minHand.castShadow = false;
      local.wallClockMinPivot = minPivot;

      // Slim red sweep second hand pivoting +0.003 m proud of minute hand front face (zero Z-fighting!).
      const secPivot = new THREE.Group();
      secPivot.name = "prologue_wall_clock_sec";
      secPivot.position.set(0, 0, zDial + 0.0145);
      grp.add(secPivot);
      const secHand = mesh(new THREE.BoxGeometry(0.0065 * scaleK, 0.34 * scaleK, 0.003), secMat, secPivot);
      secHand.position.set(0, 0.115 * scaleK, 0);
      secHand.castShadow = false;
      local.wallClockSecPivot = secPivot;

      // Center brass boss cap.
      const cap = mesh(new THREE.CylinderGeometry(0.021 * scaleK, 0.021 * scaleK, 0.016, 16), brassMat, grp);
      cap.rotation.x = Math.PI / 2;
      cap.position.set(0, 0, zDial + 0.011);
      cap.castShadow = false;

      if (!local.wallClocks) local.wallClocks = [];
      local.wallClocks.push({ hourPivot: hourPivot, minPivot: minPivot, secPivot: secPivot, face: face, group: grp });
      return grp;
    }

    function setWallClockTime(totalMinutes, seconds) {
      const clocks = local.wallClocks && local.wallClocks.length
        ? local.wallClocks
        : (local.wallClockHourPivot && local.wallClockMinPivot ? [{ hourPivot: local.wallClockHourPivot, minPivot: local.wallClockMinPivot, secPivot: local.wallClockSecPivot }] : []);
      if (!clocks.length) return;
      const mins = ((totalMinutes % 720) + 720) % 720;
      const minAngle = -((mins % 60) / 60) * Math.PI * 2;
      const hourAngle = -(mins / 720) * Math.PI * 2;
      const sec = ((Math.floor(seconds || 0) % 60) + 60) % 60;
      const secAngle = -(sec / 60) * Math.PI * 2;
      for (let i = 0; i < clocks.length; i++) {
        clocks[i].hourPivot.rotation.z = hourAngle;
        clocks[i].minPivot.rotation.z = minAngle;
        if (clocks[i].secPivot) clocks[i].secPivot.rotation.z = secAngle;
      }
    }

    function syncWallClock(tSec) {
      if (!local.wallClockHourPivot && !(local.wallClocks && local.wallClocks.length)) return;
      let targetMin = (ctx.getState && ctx.getState().clockMin) || 540;
      if (isPress(phase)) {
        if (local.shiftStage === "clock_look") targetMin = 540;
        else if (local.shiftStage === "drop_box") targetMin = 535;
        else if (local.shiftStage === "lift_box") targetMin = 525;
        else if (local.shiftStage === "get_jack") targetMin = 515;
        else targetMin = 360 + Math.min(PRESS_BRACKET_TARGET, local.moved || 0) * 28;
      }
      setWallClockTime(targetMin, tSec);
    }

    function startClockLookBeat() {
      if (!space || space.id !== "plant_floor") return;
      local.shiftStage = "clock_look";
      if (local.wallClockFace) startClockLook(local.wallClockFace);
      later(0.65, function () {
        play("p_pro_nine_oclock", function () {
          // Shift horn / bell, wind down presses & conveyor, fade to black, and cut straight to All-Hands!
          sfx("sfx_order_chime");
          local.running = false;
          local.winding = 0;
          tween(1.4, function (k) { local.winding = k; });
          if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_stopped");
          later(0.75, function () {
            fadeOut(function () {
              dropClockLook();
              advance("press");
            });
          });
        });
      });
    }

    // ---------- Sequencing ----------
    let gen = 0; // bumped on every phase change and on end, so stale callbacks do nothing
    let phase = null;
    function later(sec, fn) { const g = gen; after(sec, function () { if (g === gen) fn(); }); }
    function afterLoadingScreen(fn) {
      const boot = window.EPI_BOOT;
      if (!boot || !boot.isShown()) fn(); else later(0.2, function () { afterLoadingScreen(fn); });
    }
    // Plays one line and calls done when it ends: "epiphany:voice-ended" for lines, "epiphany:thought-ended" for thoughts.
    // A line with no recording yet ends at once: it still holds its reading time (0.055 s a character, about a
    // spoken pace) before the next one, so a conversation stays readable until its clips exist.
    function play(id, done) {
      const line = STORY.LINES[id], g = gen, thought = !!(line && line.kind === "p");
      const ev = thought ? "epiphany:thought-ended" : "epiphany:voice-ended";
      const spKey = !thought && line && line.speaker ? SPEAKER[line.speaker] : null;
      let startedAt = null;
      let settled = false;
      let retries = 0;
      const MAX_RETRIES = 25;
      const textLen = line && line.text ? line.text.length : 40;
      const maxWait = Math.max(9.0, Math.min(22.0, textLen * 0.11 + 6.0));
      function clearSp() {
        if (spKey && local.activeLineId === id) { local.activeSpeaker = null; local.activeLineId = null; }
      }
      function settle(fromWatchdog) {
        if (settled) return;
        settled = true;
        window.removeEventListener(ev, fin);
        const rest = (fromWatchdog || startedAt === null) ? 0 : Math.max(0, textLen * 0.055 - (runT - startedAt));
        const finishLine = function () { clearSp(); if (done && g === gen) done(); };
        if (g === gen) { if (rest > 0.05) later(rest, finishLine); else finishLine(); } else clearSp();
      }
      function fin(e) {
        if (e && e.detail && e.detail.key && e.detail.key !== id) return;
        settle(false);
      }
      window.addEventListener(ev, fin);
      // Ironclad per-line safety watchdog so no locker room or all-hands conversation can ever hang.
      later(maxWait, function () {
        if (!settled && g === gen) settle(true);
      });
      // A thought waits its turn behind any line or thought until it plays; only a phase change or retry cap drops it.
      (function tryPlay() {
        if (settled || g !== gen) { window.removeEventListener(ev, fin); clearSp(); return; }
        const at = thought ? null : voiceAt(id);
        if (!thought) focusOn(id);
        if (id === "v_ah_mgr_leaner") local.allHandsTensionTarget = Math.max(local.allHandsTensionTarget || 0, 0.55);
        else if (id === "v_ah_mgr_staffing" || id === "v_ah_mgr_thanks" || id === "v_ah_marek" || id === "v_ah_hector" || id === "v_ah_stan") {
          local.allHandsTensionTarget = 1.0;
          if (local.allHandsFreezeAt === undefined) local.allHandsFreezeAt = runT;
        }
        if (spKey) { local.activeSpeaker = spKey; local.activeLineId = id; }
        startedAt = runT;
        const ok = K.line(id, at ? { at: at } : undefined);
        if (ok === false) {
          retries++;
          if (retries <= MAX_RETRIES) later(0.3, tryPlay);
          else settle(true);
        }
      })();
    }
    // Runs a list of line ids, pauses (numbers, seconds) and calls (functions) in order.
    function chain(list, done) {
      let i = 0;
      (function next() {
        if (i >= list.length) { if (done) done(); return; }
        const it = list[i++];
        if (typeof it === "number") later(it, next);
        else if (typeof it === "function") { it(); next(); }
        else play(it, next);
      })();
    }
    function advance(id) {
      const r = SIM.prologueAdvance(ctx.getState(), id);
      if (!r.ok) return false;
      ctx.setState(r.state);
      gen++;
      if (r.handedOff) finish(); else enterPhase(r.state.prologue.phase, false);
      return true;
    }
    // Fades out, runs then(done), and fades back in once done is called (after a space has loaded).
    function cut(then) { fadeOut(function () { then(function () { later(0.3, fadeIn); }); }); }
    function sitLot(instant) {
      FP().sitIn(local.lotSeat, node("plant_lot_player_stand"), { instant: !!instant });
    }

    // After changing at the locker (or resuming at clock_in), stand at the locker stand point facing down the aisle
    // toward the locker room exit, level (pitch 0).
    function poseAfterLockerChange() {
      if (!node("plant_entrance_locker_stand")) return;
      const st = wp("plant_entrance_locker_stand");
      const ex = node("plant_entrance_locker_room_exit") ? wp("plant_entrance_locker_room_exit") : wp("plant_entrance_time_clock");
      FP().setPose({ x: st.x, z: st.z, yaw: yawTo(st, ex), pitch: 0 });
    }
    // Straight-on stand point in front of the time clock display, along the display's outward normal into the corridor.
    function clockStand(dist) {
      const disp = node("plant_entrance_time_clock_display") ? wp("plant_entrance_time_clock_display") : wp("plant_entrance_time_clock");
      const body = wp("plant_entrance_time_clock");
      let nx = disp.x - body.x, nz = disp.z - body.z;
      const nLen = Math.hypot(nx, nz);
      if (nLen > 1e-4) { nx /= nLen; nz /= nLen; }
      else {
        const sp = space && space.mount && space.mount.spawn;
        const sx = sp ? sp.x - disp.x : 0, sz = sp ? sp.z - disp.z : 1;
        const sLen = Math.hypot(sx, sz);
        if (sLen > 1e-4) { nx = sx / sLen; nz = sz / sLen; } else { nx = -1; nz = 0; }
      }
      const d = dist || 0.78;
      return { x: disp.x + nx * d, y: disp.y, z: disp.z + nz * d, disp: disp, nx: nx, nz: nz };
    }

    function slideEnvelope() {
      if (!local.envelope || local.envelopeSlid || !local.envelopeStartPos || !local.envelopeEndPos) return;
      local.envelopeSlid = true;
      local.lindaPushUntil = runT + 1.15;
      sfx("sfx_box_pack");
      const env = local.envelope;
      const from = local.envelopeStartPos.clone();
      const to = local.envelopeEndPos.clone();
      const rot0 = local.envelopeBaseRotY || env.rotation.y;
      tween(0.95, function (k) {
        const e = ease(k);
        env.position.lerpVectors(from, to, e);
        env.rotation.y = rot0 + 0.085 * e;
        if (hits.plant_floor_envelope) hits.plant_floor_envelope.position.copy(env.position);
      });
    }

    // resume: the phase was loaded from a save (or the prologue just started), so the player starts at its space.
    function enterPhase(id, resume) {
      phase = id;
      local.activeSpeaker = null;
      local.activeLineId = null;
      if (FP() && FP().setHaulConstraint) FP().setHaulConstraint(null);
      setDriveHint("");
      if (id === "locker_room" || id === "all_hands" || id === "take_envelope" || id === "walk_out") {
        if (ctx.audio && ctx.audio.clearVoiceQueue) ctx.audio.clearVoiceQueue(true);
      }
      dropShot();
      dropClockLook();
      if (id === "lot") {
        // The opening line waits for the lot to mount and the loading screen to lift, then a 1 s beat.
        enterSpace("plant_lot", function () {
          sitLot(true);
          afterLoadingScreen(function () { later(1.0, function () { chain(["n_pro_open", 0.5, "p_pro_early"]); }); });
        });
      } else if (id === "locker_room") {
        // The hallway (the flyer), then the locker room talk; the locker opens once the talk is over (tickZones).
        clockText = hhmm(ctx.getState().clockMin);
        local.talkStarted = false; local.talkDone = false; local.changing = false; local.flyerTalkCanceled = false;
        const go = function (done) { enterSpace("plant_entrance", done); };
        if (resume) go(); else cut(go);
      } else if (id === "clock_in") {
        // Changed, in the same hallway: only the clock's time moves on (a resumed save mounts the hallway).
        clockText = hhmm(ctx.getState().clockMin);
        local.clocking = false;
        if (!resume && space && space.id === "plant_entrance") {
          drawClock();
          buildCorridorWalkers(space.props);
        }
        else enterSpace("plant_entrance", function () {
          // A resumed save starts where the change left him: at his locker facing the aisle exit, pitch 0.
          poseAfterLockerChange();
        });
      } else if (isPress(id)) {
        // Single physical shift: load 5 brackets off Press 4's chute/belt into the parts box, grab the pallet jack,
        // lift and wheel the box to Staging, look up at the 9:00 clock, and cut straight to All-Hands.
        local.moved = 0;
        local.running = true;
        local.carrying = false;
        local.shiftStage = "load_brackets";
        local.holdingJack = false;
        local.carryingBox = false;
        local.jackAnimating = false;
        local.jackPrevPose = null;
        if (local.tubbed === undefined) local.tubbed = 0;
        const go = function (done) { enterSpace("plant_floor", function () { atStation(); if (done) done(); }); if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_floor"); };
        if (resume) go();
        else cut(go);
      } else if (id === "all_hands") {
        // Cut straight into the gathered 9:00 AM all-hands meeting inside the Break Room (plant_entrance).
        local.speech = false;
        local.running = false;
        local.winding = 1;
        local.shiftStage = null;
        local.holdingJack = false;
        local.carryingBox = false;
        clockText = hhmm(ctx.getState().clockMin);
        enterSpace("plant_entrance", function () {
          const at = breakRoomPlayerSpot(), S = breakRoomStageSpot();
          FP().setPose({ x: at.x, z: at.z, yaw: yawTo(at, S), pitch: 0.0 });
          after(0.25, fadeIn);
          local.speech = true;
          later(1.0, startSpeech);
        });
        if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_stopped");
      } else if (id === "follow") {
        // Transition from the break room out onto the quiet stopped press floor, following Dale to Linda's office.
        local.followReady = false;
        const enterFollowFloor = function () {
          if (space && space.mount && space.mount.setDaylight) space.mount.setDaylight(1);
          const door = wp("plant_floor_office_door");
          const startPos = space && space.real
            ? toSpaceWorld(12.5, -18.8, 0)
            : wp("plant_floor_door_entrance").add(new THREE.Vector3(2.0, 0, 0)).setY(0);
          const daleStart = space && space.real
            ? toSpaceWorld(14.8, -18.8, 0)
            : startPos.clone().add(new THREE.Vector3(2.0, 0, 0)).setY(0);
          FP().setPose({ x: startPos.x, z: startPos.z, yaw: yawTo(startPos, door), pitch: 0 });
          if (local.dale) {
            local.dale.userData.patrol = null;
            local.dale.userData.rackCheck = false;
            local.dale.position.copy(daleStart);
            local.dale.rotation.y = Math.atan2(door.x - daleStart.x, door.z - daleStart.z);
          }
          local.followReady = true;
          daleToOffice();
          after(0.25, fadeIn);
        };
        if (resume || !space || space.id !== "plant_floor") {
          enterSpace("plant_floor", enterFollowFloor);
          if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_stopped");
        } else {
          enterFollowFloor();
        }
      } else if (id === "take_envelope") {
        const sit = function () {
          fadeIn();
          placeDaleInOffice();
          if (local.linda) local.linda.userData.lookAt = "player";
          if (local.envelope && local.envelopeStartPos) {
            local.envelope.visible = true;
            local.envelope.position.copy(local.envelopeStartPos);
            local.envelopeSlid = false;
          }
          FP().sitIn(local.chairSeat, local.chairStand, { instant: !!resume, exitKeys: false });
          later(1.2, function () {
            chain(["v_pro_linda_seat", 0.4, "v_pro_linda_cut", 0.4, "v_pro_dale_work", 0.4, "p_pro_eleven", 0.4,
              function () { slideEnvelope(); }, "v_pro_linda_envelope"], function () {
                slideEnvelope();
                local.envelopeReady = true;
              });
          });
        };
        if (resume) enterSpace("plant_floor", function () { sit(); }); else sit();
      } else if (id === "return_badge") {
        const ask = function () { if (local.linda) local.linda.userData.lookAt = "player"; play("v_pro_linda_badge", function () { local.badgeReady = true; }); };
        if (resume) enterSpace("plant_floor", function () { placeDaleInOffice(); FP().sitIn(local.chairSeat, local.chairStand, { instant: true, exitKeys: false }); local.envelope.visible = false; ask(); });
        else ask();
      } else if (id === "walk_out") {
        // Off the floor: the state's walk out is three scenes (walk_out, clear_locker, to_car), one per space.
        if (resume) {
          enterSpace("plant_floor", function () {
            local.standing = true;
            ensureWalkoutCoworkers();
            const d = wp("plant_floor_office_door"), ex = wp("plant_floor_door_entrance");
            const outAt = space && space.real ? new THREE.Vector3(d.x - 1.35, 0, d.z - 0.50) : new THREE.Vector3(d.x - 0.9, 0, d.z);
            FP().setPose({ x: outAt.x, z: outAt.z, yaw: yawTo(outAt, ex), pitch: 0 });
          });
          return;
        }
        ensureWalkoutCoworkers();
        chain(["v_pro_dale_sorry", 0.6], function () {
          const officeDoor = node("plant_floor_office_door");
          if (officeDoor && officeDoor.userData && isFinite(officeDoor.userData.openDeg)) {
            swingDoor(officeDoor, officeDoor.userData.openDeg, 0.50, 8.0);
          }
          FP().exitFocus();
          local.standing = true;
          later(1.2, function () { play("p_pro_dont_look"); });
        });
      } else if (id === "clear_locker") {
        local.bagged = false; local.saidBadge = false;
        enterSpace("plant_entrance", function () {
          const d = wp("plant_entrance_door_floor"), sp = space.mount.spawn;
          const at = { x: d.x + (sp.x - d.x) * 0.25, z: d.z + (sp.z - d.z) * 0.25 }; // just inside the door from the floor
          // Facing up the corridor, away from the floor doors (the locker room is off it; the arrow leads there).
          FP().setPose({ x: at.x, z: at.z, yaw: yawTo(at, sp), pitch: 0 });
        });
      } else if (id === "to_car") {
        enterSpace("plant_lot", function () {
          const d = wp("plant_lot_entrance_door"), car = wp("plant_lot_car_door");
          const at = d.clone().addScaledVector(car.clone().sub(d).setY(0).normalize(), 1.6);
          FP().setPose({ x: at.x, z: at.z, yaw: yawTo(at, car), pitch: 0 });
          later(0.8, function () { play("p_pro_okay"); });
        }, { timeOfDay: "morning" });
      } else if (id === "drive") {
        runDrive(resume);
      }
    }
    function hhmm(min) { const m = Math.round(min) % 1440; return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0"); }
    function walkPerson(p, path, speed, done) {
      const pts = path.map(function (q) { return q.clone().setY(0); });
      const token = (p.userData.walkToken = (p.userData.walkToken || 0) + 1);
      p.userData.faceYaw = undefined;
      if (!pts.length) {
        p.userData.walking = false;
        p.userData.walk = null;
        p.userData.dirX = 0; p.userData.dirZ = 0;
        stride(p, p.userData.walkPhase || 0, 0, 0);
        if (done) done();
        return;
      }
      const prevWalk = p.userData.walk;
      p.userData.walking = true;
      p.userData.walk = {
        pts: pts,
        idx: 0,
        targetSpeed: Math.max(0.35, speed || 1.15),
        curSpeed: prevWalk ? prevWalk.curSpeed : 0,
        amp: prevWalk ? prevWalk.amp : 0,
        phase: isFinite(p.userData.walkPhase) ? p.userData.walkPhase : 0,
        headLeadYaw: prevWalk ? prevWalk.headLeadYaw : 0,
        token: token,
        done: function () {
          if (p.userData.walkToken !== token) return;
          if (done) done();
        }
      };
    }
    // The player's place on the line: at the station, facing the out-conveyor's end, eyes on the belt.
    function atStation() {
      const st = wp("plant_floor_station"), end = wp("plant_floor_out_conveyor");
      FP().setPose({ x: st.x, z: st.z, yaw: yawTo(st, end), pitch: -0.3 });
    }
    // After the speech Dale comes across the break room to the player, asks him into the office, and cuts out to the floor.
    function daleComesOver() {
      const pose = FP().getPose(), me = new THREE.Vector3(pose.x, 0, pose.z);
      const dir = local.dale.position.clone().sub(me).setY(0);
      if (dir.lengthSq() > 1e-4) dir.normalize(); else dir.set(1, 0, 0);
      local.dalePinned = true;
      local.dale.userData.lookAt = "player";
      walkPerson(local.dale, [me.clone().addScaledVector(dir, 1.3)], 1.2, function () {
        local.dale.userData.faceYaw = yawFrom(local.dale, camPos());
        chain(["v_pro_dale_office", 0.3, "p_pro_minute"], function () {
          fadeOut(function () { advance("all_hands"); });
        });
      });
    }
    function daleToOffice() {
      const door = wp("plant_floor_office_door");
      local.dale.userData.lookAt = null;
      walkPerson(local.dale, [new THREE.Vector3(door.x - 1.5, 0, door.z), new THREE.Vector3(door.x, 0, door.z), officeDaleSpot()], 1.2, faceDaleAtRoger);
    }
    function officeDaleSpot() {
      const l = wp("plant_floor_linda");
      const cp = node("plant_floor_office_chair_player") ? wp("plant_floor_office_chair_player") : wp("plant_floor_office_desk");
      const toL = l.clone().sub(cp).setY(0).normalize();
      const right = new THREE.Vector3(-toL.z, 0, toL.x);
      return l.clone().addScaledVector(right, 0.68).addScaledVector(toL, 0.12).setY(0);
    }
    function faceDaleAtRoger() {
      if (!local.dale) return;
      const cp = node("plant_floor_office_chair_player") ? wp("plant_floor_office_chair_player") : wp("plant_floor_office_desk");
      const yaw = Math.atan2(cp.x - local.dale.position.x, cp.z - local.dale.position.z);
      local.dale.rotation.y = yaw;
      local.dale.userData.faceYaw = yaw;
      local.dale.userData.lookAt = "player";
      local.dalePinned = false;
    }
    function ensureWalkoutCoworkers() {
      if (!space || space.id !== "plant_floor" || !space.props || local.walkoutCrewBuilt) return;
      local.walkoutCrewBuilt = true;
      local.people = local.people || {};
      // Quietly station 3 coworkers along the Press 3 / main aisle sightline so the layoff walk-out lands
      // emotionally instead of walking through an empty warehouse (all spots verified >= 0.55 m open concrete).
      const spots = space.real
        ? [
            ["marek", toSpaceWorld(10.2, -24.6, 0), 0.72, "walkout_shift_l"],
            ["hector", toSpaceWorld(4.8, -28.5, 0), 1.48, "clasped"],
            ["stan", toSpaceWorld(2.6, -21.8, 0), 1.18, "walkout_shift_r"]
          ]
        : [
            ["marek", wp("plant_floor_door_entrance").add(new THREE.Vector3(4.5, 0, -4.5)).setY(0), 0.72, "walkout_shift_l"],
            ["hector", wp("plant_floor_door_entrance").add(new THREE.Vector3(2.2, 0, -6.0)).setY(0), 1.48, "clasped"]
          ];
      spots.forEach(function (s) {
        if (local.people[s[0]]) return;
        const g = figure(space.props, s[0], s[1], s[2], {
          idlePose: s[3],
          baseYaw: s[2],
          faceYaw: s[2],
          walkoutWatcher: true,
          glancedAt: -1
        });
        local.people[s[0]] = g;
      });
    }
    function placeDaleInOffice() {
      if (!local.dale) return;
      local.dale.userData.patrol = null;
      local.dale.userData.rackCheck = false;
      local.dale.userData.walkToken = (local.dale.userData.walkToken || 0) + 1;
      local.dale.userData.walking = false;
      local.dale.userData.walk = null;
      local.dale.userData.dirX = 0; local.dale.userData.dirZ = 0;
      stride(local.dale, 0, 0, 0);
      local.dale.position.copy(officeDaleSpot());
      faceDaleAtRoger();
    }

    // ---------- What E does ----------
    const anchorItems = {};
    // reach (meters) overrides the controller's use reach for a thing the player cannot get close to.
    function item(anchor, label, when, action, reach) {
      const def = K.addItem({ id: "pro_" + anchor, label: label, mesh: new THREE.Object3D(), station: "any", reach: reach, when: function () { return K.isPrologue() && !!hits[anchor] && space && when(); }, action: action });
      Object.defineProperty(def, "mesh", { get: function () { return hits[anchor] || dummy; } });
      anchorItems[anchor] = def;
    }
    const dummy = new THREE.Object3D();
    item("plant_lot_entrance_door", "Door", function () { return phase === "lot" && !FP().isFocused(); }, function () { advance("lot"); }, 2.0);
    item("plant_lot_car_door", "Car", function () { return phase === "to_car" && !FP().isFocused(); }, function () {
      sitLot(false);
      later(1.2, function () { fadeOut(function () { advance("to_car"); }); });
    });
    item("plant_entrance_time_clock", "Time clock", function () { return phase === "clock_in" && !local.clocking; }, function () {
      local.clocking = true;
      const cs = clockStand(0.75);
      FP().enterFocus(new THREE.Vector3(cs.x, cs.disp.y + 0.03, cs.z), cs.disp, { blendSec: 0.25, exitKeys: false });
      local.clockFocus = true;
      clockText = "IN " + hhmm(ctx.getState().clockMin); drawClock(); K.blip(1800, 1800, 0.08, 0.05, "square");
      later(0.85, function () { advance("clock_in"); });
    });
    item("plant_entrance_locker", "Locker", function () { return (phase === "locker_room" && local.talkDone && !local.changing) || (phase === "clear_locker" && !local.bagged); }, function () {
      const pv = local.lockerPivot;
      const h = local.lockerHome || 0, o = local.lockerOpen || 0;
      if (phase === "locker_room") {
        // Getting changed: the door opens, a fade, and he is in work clothes; the crew has gone out to the floor.
        local.changing = true;
        tween(0.5, function (k) { if (pv) pv.rotation.y = h + o * ease(k); }, function () {
          fadeOut(function () {
            if (pv) pv.rotation.y = h + o * 0.62;
            const clothes = node("plant_entrance_locker_clothes"); if (clothes) clothes.visible = false; // he has them on
            Object.keys(local.people || {}).forEach(function (k) { local.people[k].visible = false; });
            poseAfterLockerChange();
            advance("locker_room");
            later(0.9, fadeIn);
          });
        });
        return;
      }
      tween(0.5, function (k) { if (pv) pv.rotation.y = h + o * ease(k); }, function () {
        if (phase === "clear_locker" && !local.bagged) {
          local.bagged = true; play("p_pro_money");
          ["plant_entrance_locker_thermos", "plant_entrance_locker_photo"].forEach(function (n) { const x = node(n); if (x) x.visible = false; });
        }
        later(1.4, function () { tween(0.5, function (k) { if (pv) pv.rotation.y = h + o * (1 - ease(k)); }); });
      });
    }, 2.0); // the locker bank stops the player about 1.5 m from the door
    item("plant_floor_out_conveyor", "Bracket", function () {
      if (!isPress(phase) || local.shiftStage !== "load_brackets" || !local.running || local.carrying || local.moved >= PRESS_BRACKET_TARGET) return false;
      const conv = local.conveyor;
      return !!(conv && conv.length > 0 && conv[conv.length - 1].s >= -1.25);
    }, function () {
      local.carrying = true;
      // Pop the lead bracket immediately off the belt so the queue glides forward while Roger carries this one.
      // New parts strictly enter from Press 4's die via the chute, never mid-belt.
      const lead = local.conveyor.pop();
      const b = lead.mesh;
      const n = local.moved;
      const localSlot = new THREE.Vector3(
        -0.22 + (n % 3) * 0.22,
        0.53 + Math.floor(n / 3) * 0.045,
        -0.24 + (n % 2) * 0.38
      );
      const from = b.position.clone();
      const to = local.tubGroup ? local.tubGroup.localToWorld(localSlot.clone()) : local.tubPos.clone().add(localSlot);
      sfx("sfx_metal_pick");
      tween(0.65, function (k) {
        const e = ease(k);
        b.position.lerpVectors(from, to, e);
        b.position.y += Math.sin(k * Math.PI) * 0.34;
        b.rotation.z = e * 0.85;
      }, function () {
        if (local.tubGroup) {
          local.tubGroup.add(b);
          b.position.copy(localSlot);
          b.rotation.set(0.12 * ((n % 3) - 1), n * 0.72, 0.16 * ((n % 2) ? 1 : -1));
        }
        local.moved++;
        local.tubbed++;
        local.carrying = false;
        sfx("sfx_metal_fit");
        K.burst(0.05, 0.12, "bandpass", 2400, 4);
        if (local.moved === 3) play("p_pro_rhythm");
        if (local.moved >= PRESS_BRACKET_TARGET) {
          local.shiftStage = "get_jack";
          sfx("sfx_order_chime");
        }
      });
    }, 2.2);
    // Oriented 2D collision footprints for the manual pallet jack (empty forks vs loaded 0.90 x 1.20 m parts box).
    const PALLET_JACK_EMPTY_SAMPLES = [
      [-0.28, -1.42], [0, -1.42], [0.28, -1.42],
      [-0.28, -0.80], [0.28, -0.80],
      [-0.28, -0.18], [0.28, -0.18],
      [0, 0.04]
    ];
    const PALLET_JACK_LOADED_SAMPLES = [
      [-0.46, -1.46], [0, -1.46], [0.46, -1.46],
      [-0.46, -1.06], [0.46, -1.06],
      [-0.46, -0.66], [0.46, -0.66],
      [-0.46, -0.26], [0, -0.26], [0.46, -0.26],
      [-0.26, -0.02], [0.26, -0.02],
      [0, -0.86], [0, 0.18]
    ];
    function syncPalletJackHaulConstraint(initialYaw) {
      const fp = FP();
      if (!fp || !fp.setHaulConstraint) return;
      if (!local.holdingJack) {
        fp.setHaulConstraint(null);
        setDriveHint("");
        return;
      }
      const loaded = !!local.carryingBox;
      fp.setHaulConstraint({
        initialYaw: isFinite(initialYaw) ? initialYaw : (fp.getPose ? fp.getPose().yaw : 0),
        forwardSpeed: loaded ? 1.48 : 1.55,
        reverseSpeed: loaded ? 0.94 : 1.05,
        turnRateMoving: loaded ? 0.86 : 0.98,
        turnRateIdle: loaded ? 0.42 : 0.52,
        maxMouseTurnRate: loaded ? 0.88 : 1.0,
        headLookLimit: 0.78,
        lead: loaded ? 0.90 : 0.96,
        minClearance: loaded ? 0.12 : 0.10,
        samples: loaded ? PALLET_JACK_LOADED_SAMPLES : PALLET_JACK_EMPTY_SAMPLES,
        clearanceFn: space && space.navField ? floorClearanceForJack : null
      });
    }
    item("plant_floor_pallet_jack", "Pallet jack", function () {
      return isPress(phase) && local.shiftStage === "get_jack" && !local.holdingJack && !local.jackAnimating;
    }, function () {
      local.holdingJack = true;
      local.shiftStage = "lift_box";
      local.jackPrevPose = null;
      syncPalletJackHaulConstraint();
      sfx("sfx_metal_pick");
      if (local.jackHandle) {
        const h0 = local.jackHandle.rotation.x;
        tween(0.28, function (k) { if (local.jackHandle) local.jackHandle.rotation.x = h0 + (0.28 - h0) * ease(k); });
      }
    }, 2.6);
    item("plant_floor_parts_box", "Parts box", function () {
      return isPress(phase) && local.shiftStage === "lift_box" && local.holdingJack && !local.carryingBox && !local.jackAnimating;
    }, function () {
      local.jackAnimating = true;
      const jack = local.jackGroup;
      const forks = local.jackForks;
      const handle = local.jackHandle;
      const tub = local.tubGroup;
      const tubPos0 = tub.position.clone();
      const tubYaw0 = tub.rotation.y;
      const jackPos0 = jack.position.clone();
      const jackYaw0 = jack.rotation.y;
      const p = FP().getPose();
      // Compute clean collision-free approach yaw for the pallet jack so lifting never clips adjacent static tubs.
      let approachYaw = p.yaw;
      let fx = -Math.sin(approachYaw), fz = -Math.cos(approachYaw);
      let jackTargetPos = new THREE.Vector3(tubPos0.x - fx * 0.86, 0, tubPos0.z - fz * 0.86);
      if (floorClearanceForJack(jackTargetPos.x, jackTargetPos.z) < 0.14) {
        const toPlayerYaw = Math.atan2(tubPos0.x - p.x, tubPos0.z - p.z) + Math.PI;
        fx = -Math.sin(toPlayerYaw); fz = -Math.cos(toPlayerYaw);
        approachYaw = toPlayerYaw;
        jackTargetPos = new THREE.Vector3(tubPos0.x - fx * 0.86, 0, tubPos0.z - fz * 0.86);
      }
      let pump1 = false, pump2 = false;
      sfx("sfx_metal_fit");
      tween(0.65, function (k) {
        if (k < 0.35) {
          const u = ease(k / 0.35);
          jack.position.lerpVectors(jackPos0, jackTargetPos, u);
          jack.rotation.y = jackYaw0 + wrapA(approachYaw - jackYaw0) * u;
          if (handle) handle.rotation.x = 0.46;
        } else {
          const u = (k - 0.35) / 0.65;
          if (!pump1 && u > 0.12) { pump1 = true; sfx("sfx_ratchet"); }
          if (!pump2 && u > 0.58) { pump2 = true; sfx("sfx_ratchet"); }
          if (handle) handle.rotation.x = 0.46 + Math.sin(u * Math.PI * 2) * 0.56;
          const lift = ease(u);
          if (forks) forks.position.y = lift * 0.145;
          // Forks contact the tub underside (0.13 m) at lift ~ 0.35 and lift skids cleanly 10 cm off floor.
          const tubLift = Math.max(0, (lift - 0.34) / 0.66);
          tub.position.set(tubPos0.x, tubLift * 0.10, tubPos0.z);
          tub.rotation.y = tubYaw0 + wrapA(approachYaw - tubYaw0) * lift;
        }
      }, function () {
        if (forks) {
          forks.position.y = 0.145;
          forks.add(tub);
          // Offset box forward to z = -0.86 so its rear steel wall (-0.24) clears headboard (-0.17) and tiller (+0.08..+0.50).
          tub.position.set(0, -0.045, -0.86);
          tub.rotation.set(0, 0, 0);
        }
        if (handle) handle.rotation.x = 0.42;
        local.carryingBox = true;
        local.jackAnimating = false;
        local.shiftStage = "drop_box";
        syncPalletJackHaulConstraint(jack.rotation.y);
        sfx("sfx_torque_click");
      });
    }, 2.8);
    item("plant_floor_staging_bay", "Staging bay", function () {
      return isPress(phase) && local.shiftStage === "drop_box" && local.holdingJack && local.carryingBox && !local.jackAnimating;
    }, function () {
      local.jackAnimating = true;
      local.holdingJack = false;
      local.carryingBox = false;
      syncPalletJackHaulConstraint();
      const jack = local.jackGroup;
      const forks = local.jackForks;
      const handle = local.jackHandle;
      const tub = local.tubGroup;
      const stg = local.stagingPos;
      // Detach tub back into world props so it settles smoothly onto the wooden staging pallet.
      const tubStartWorld = new THREE.Vector3();
      const tubStartQuat = new THREE.Quaternion();
      tub.getWorldPosition(tubStartWorld);
      tub.getWorldQuaternion(tubStartQuat);
      space.props.add(tub);
      tub.position.copy(tubStartWorld);
      tub.quaternion.copy(tubStartQuat);
      const tubEndPos = new THREE.Vector3(stg.x, 0.14, stg.z);
      const tubEndQuat = new THREE.Quaternion();
      const jackStartPos = jack.position.clone();
      const jackStartYaw = jack.rotation.y;
      const parkPos = new THREE.Vector3(stg.x + (space.real ? 1.45 : 1.35), 0, stg.z - 0.12);
      const parkYaw = yawTo(parkPos, stg);
      sfx("sfx_spring_click");
      tween(0.60, function (k) {
        const e = ease(k);
        tub.position.lerpVectors(tubStartWorld, tubEndPos, e);
        tub.quaternion.slerpQuaternions(tubStartQuat, tubEndQuat, e);
        if (forks) forks.position.y = 0.13 * (1 - e);
        if (handle) handle.rotation.x = 0.46 + (0.14 - 0.46) * e;
        if (k > 0.45) {
          const u = ease((k - 0.45) / 0.55);
          jack.position.lerpVectors(jackStartPos, parkPos, u);
          jack.rotation.y = jackStartYaw + wrapA(parkYaw - jackStartYaw) * u;
        }
      }, function () {
        tub.position.copy(tubEndPos);
        tub.quaternion.copy(tubEndQuat);
        if (forks) forks.position.y = 0;
        if (handle) handle.rotation.x = 0.14;
        jack.position.copy(parkPos);
        jack.rotation.y = parkYaw;
        local.jackAnimating = false;
        sfx("sfx_box_pack");
        startClockLookBeat();
      });
    }, 2.8);
    item("plant_floor_envelope", "Envelope", function () { return phase === "take_envelope" && local.envelopeReady; }, function () {
      local.envelopeReady = false;
      const env = local.envelope, from = env.position.clone();
      const to = local.chairSeat ? from.clone().lerp(local.chairSeat.position, 0.55) : from.clone().add(new THREE.Vector3(0, 0.25, 0.45));
      to.y = Math.max(from.y + 0.22, to.y - 0.12);
      sfx("sfx_box_pack");
      tween(0.6, function (k) { env.position.lerpVectors(from, to, ease(k)); env.rotation.x = -0.6 * ease(k); }, function () { env.visible = false; later(0.3, function () { advance("take_envelope"); }); });
    });
    item("plant_floor_badge_drop", "Badge", function () { return phase === "return_badge" && local.badgeReady; }, function () {
      local.badgeReady = false;
      local.badgeDesk.visible = true;
      const y0 = local.badgeBaseY !== undefined ? local.badgeBaseY : local.badgeDesk.position.y;
      const r0 = local.badgeDesk.rotation.y;
      tween(0.28, function (k) {
        const e = ease(k);
        local.badgeDesk.position.y = y0 + (1 - e) * 0.042;
        local.badgeDesk.rotation.y = r0 - (1 - e) * 0.09;
      }, function () { sfx("sfx_metal_pick"); });
      K.burst(0.03, 0.1, "bandpass", 1500, 2);
      later(0.65, function () { advance("return_badge"); });
    });

    // Optional non-blocking prologue micro-interactions (concise notices, tactile SFX, subtle animations).
    item("plant_lot_smoker", "Smokers pad", function () { return phase === "lot" && !FP().isFocused(); }, function () {
      if (local.smoker) {
        local.smoker.userData.lookAt = "player";
        local.smoker.userData.nodUntil = runT + 0.85;
      }
      sfx("sfx_ui_click");
      showNotice(pickNotice("lot_smoker"));
    }, 2.5);
    item("plant_lot_notice", "Shift notice", function () { return phase === "lot" && !FP().isFocused(); }, function () {
      sfx("sfx_ui_click");
      showNotice(pickNotice("lot_notice"));
    }, 2.2);
    item("plant_lot_dash", "Thermos & dash", function () { return phase === "lot" && FP().isFocused(); }, function () {
      sfx("sfx_metal_pick");
      if (local.carThermos) {
        const th = local.carThermos, baseZ = th.rotation.z;
        tween(0.32, function (k) { th.rotation.z = baseZ + Math.sin(k * Math.PI * 2) * 0.09 * (1 - k); }, function () { th.rotation.z = baseZ; });
      }
      showNotice(pickNotice("lot_dash"));
    }, 1.6);
    item("plant_entrance_flyer", "Flyer", function () {
      return (phase === "locker_room" || phase === "clock_in" || phase === "clear_locker") && !shot && !FP().isFocused() && !!local.flyer;
    }, function () {
      if (!local.flyer) return;
      if (phase === "locker_room" && !local.saidFlyer) {
        local.saidFlyer = true;
        startShot(local.flyer);
        later(0.5, function () {
          if (local.flyerTalkCanceled) return;
          play("p_pro_flyer", function () {
            later(0.6, function () {
              if (!local.flyerTalkCanceled) play("p_pro_nothing");
            });
          });
        });
      } else {
        startShot(local.flyer);
      }
    }, 2.6);
    item("plant_entrance_safety", "Safety record", function () { return phase === "locker_room" || phase === "clock_in" || phase === "clear_locker"; }, function () {
      sfx("sfx_ui_click");
      const n = STORY.PROLOGUE_NOTICES && STORY.PROLOGUE_NOTICES.entrance_safety;
      showNotice(n ? (phase === "clear_locker" ? n.leave : n.early) : "");
    }, 2.8);
    function playerInBreakRoom() {
      if (!space || space.id !== "plant_entrance") return false;
      const p = FP() && FP().getPose ? FP().getPose() : null;
      if (!p) return false;
      const o = space.mount && space.mount.toWorld ? space.mount.toWorld(0, 0) : { x: 0, z: 0 };
      return BIOMECH.isInsideBreakRoomLocal(p.x - o.x, p.z - o.z);
    }
    item("plant_entrance_coffee", "Coffee pot", function () {
      return (phase === "locker_room" || phase === "clock_in" || phase === "clear_locker") && !FP().isFocused() && playerInBreakRoom();
    }, function () {
      sfx("sfx_metal_pick");
      showNotice(pickNotice("entrance_coffee"));
    }, 1.8);
    item("plant_entrance_break_window", "Break room window", function () { return phase === "locker_room" || phase === "clock_in" || phase === "clear_locker"; }, function () {
      sfx("sfx_caliper_tick");
      const n = STORY.PROLOGUE_NOTICES && STORY.PROLOGUE_NOTICES.entrance_break_window;
      showNotice(n ? (phase === "clear_locker" ? n.leave : n.early) : "");
    }, 2.0);
    // Locker photo & thermos are inspectable only in clock_in so E Locker stays primary and unmistakable in locker_room & clear_locker.
    item("plant_entrance_locker_photo", "Locker photo", function () { return phase === "clock_in"; }, function () {
      sfx("sfx_ui_click");
      showNotice(pickNotice("entrance_locker_photo"));
    }, 2.0);
    item("plant_entrance_locker_thermos", "Thermos", function () { return phase === "clock_in"; }, function () {
      sfx("sfx_metal_pick");
      showNotice(pickNotice("entrance_locker_thermos"));
    }, 2.0);
    item("plant_floor_board", "Line 4 board", function () { return (isPress(phase) || phase === "all_hands" || phase === "follow" || phase === "walk_out") && !FP().isFocused(); }, function () {
      sfx("sfx_ui_click");
      const n = STORY.PROLOGUE_NOTICES && STORY.PROLOGUE_NOTICES.floor_board;
      const msg = !n ? "" : !local.running ? n.stopped : phase === "press" ? n.press : n.mid;
      showNotice(msg);
    }, 2.6);
    item("plant_floor_cooler", "Water cooler", function () { return space.id === "plant_floor" && !FP().isFocused(); }, function () {
      sfx("sfx_spring_click");
      showNotice(pickNotice("floor_cooler"));
    }, 2.2);
    item("plant_floor_safety", "Safety sign", function () { return space.id === "plant_floor" && !FP().isFocused(); }, function () {
      sfx("sfx_ui_click");
      showNotice(pickNotice("floor_safety"));
    }, 2.8);

    // ---------- Zones and looks, checked every frame ----------
    const camDir = new THREE.Vector3();
    function near(name, r) { const o = node(name); if (!o) return false; const p = FP().getPose(), v = wp(name); return Math.hypot(p.x - v.x, p.z - v.z) < (r || o.userData.radius || 1); }
    function looksAt(obj, maxDist, maxAngle) {
      const p = new THREE.Vector3(); obj.getWorldPosition(p);
      const eye = K.camera.position; const d = p.clone().sub(eye); const dist = d.length();
      K.camera.getWorldDirection(camDir);
      return dist < maxDist && d.normalize().dot(camDir) > Math.cos(maxAngle);
    }
    function tickZones() {
      if (!space || !FP()) return;
      // The entrance's spawn faces the flyer: the close-up waits until the player has had 2 s in the scene with the
      // loading screen down (space.at restarts while it is up).
      if (window.EPI_BOOT && window.EPI_BOOT.isShown()) space.at = runT;
      if (phase === "locker_room" && space.id === "plant_entrance" && !local.saidFlyer && runT - space.at > 2 && looksAt(local.flyer, 2.5, 0.45)) {
        local.saidFlyer = true;
        // The close-up (PR20) stays held on the flyer until the player explicitly exits via Back / Esc / E.
        startShot(local.flyer);
        later(0.5, function () {
          if (local.flyerTalkCanceled) return;
          play("p_pro_flyer", function () {
            later(0.6, function () {
              if (!local.flyerTalkCanceled) play("p_pro_nothing");
            });
          });
        });
      }
      // The locker room talk starts as the player comes up to its door (after the flyer close-up, if that is running).
      if (phase === "locker_room" && space.id === "plant_entrance" && !local.talkStarted && !shot && runT - space.at > 2 && local.people && local.people.stan) {
        // Just short of the room's zone (just inside its door), so the player walks in on it; the old room: its door.
        const z = node("plant_entrance_locker_room_zone"), d = wp(z ? "plant_entrance_locker_room_zone" : "plant_entrance_locker_room_door"), p = FP().getPose();
        const c = local.talkCenter, inRoom = c && Math.hypot(p.x - c.x, p.z - c.z) < 5.5;
        if (inRoom || Math.hypot(p.x - d.x, p.z - d.z) < (z ? (z.userData.radius || 1.2) + 1.5 : 2.6)) { local.talkStarted = true; startLockerTalk(); }
      }
      if (phase === "all_hands" && space.id === "plant_floor" && !local.speech && local.stage) {
        const p = FP().getPose();
        const zn = node("plant_floor_allhands_zone");
        // In the gather zone, or anywhere within the crowd's reach of the manager (7.5 m).
        if ((zn && near("plant_floor_allhands_zone", (zn.userData.radius || 2.5) + 0.5)) || Math.hypot(p.x - local.stage.x, p.z - local.stage.z) < 7.5) { local.speech = true; startSpeech(); }
      }
      if (phase === "follow" && local.followReady && near("plant_floor_office_door")) { local.followReady = false; advance("follow"); }
      if (phase === "walk_out" && space && space.id === "plant_floor") {
        if (local.standing && near("plant_floor_door_entrance")) { local.standing = false; advance("walk_out"); }
      }
      if (phase === "clear_locker" && space && space.id === "plant_entrance") {
        if (!local.saidBadge && local.bagged && near("plant_entrance_time_clock", 2.0)) { local.saidBadge = true; play("p_pro_badge"); }
        if (local.bagged && near("plant_entrance_door_lot")) { local.bagged = false; advance("clear_locker"); }
      }
    }

    // ---------- The flyer close-up (PR20) ----------
    // Tim: "When he says 'That's new' it isn't clear what he's talking about. Have the camera zoom in and focus on
    // that." And: "Have the user have to hit back or whatever to leave looking at the all hands meeting."
    // From the player's view the camera turns to the flyer and narrows to frame it, and the focus racks onto it
    // (soft at first, sharp as the zoom settles; the background stays soft). It stays held on the flyer through
    // "That's new." and "Probably nothing." until the player explicitly exits via Esc, E, Backspace, or clicking
    // the Back cue. Look input is swallowed and walking stops (game.html does not run the controller while this
    // owns the camera) only during the shot; the HUD cues hide with it.
    const SHOT_IN = 0.50, SHOT_OUT = 0.65, FLYER_FRAME_M = 0.46; // the flyer (0.28 m) fills ~60% of the height
    let shot = null;
    let shotBackEl = null;
    const shotFrom = new THREE.Quaternion(), shotTo = new THREE.Quaternion(), shotEye = new THREE.Vector3(), shotAt = new THREE.Vector3();
    const shotM = new THREE.Matrix4(), shotE = new THREE.Euler(0, 0, 0, "YXZ"), UP = new THREE.Vector3(0, 1, 0);
    function setShotBackCue(on) {
      if (typeof document === "undefined" || !document.body) return;
      if (!on) {
        if (shotBackEl) shotBackEl.classList.add("hidden");
        return;
      }
      if (!shotBackEl) {
        shotBackEl = document.createElement("button");
        shotBackEl.id = "proShotBack";
        shotBackEl.type = "button";
        shotBackEl.className = "hidden";
        shotBackEl.setAttribute("aria-label", "Back");
        shotBackEl.innerHTML = '<kbd class="epiKbd">Esc</kbd><span class="proShotSep">/</span><kbd class="epiKbd">E</kbd><span>Back</span>';
        shotBackEl.addEventListener("mousedown", function (e) { e.stopPropagation(); });
        shotBackEl.addEventListener("click", function (e) {
          e.preventDefault();
          e.stopPropagation();
          dismissShot();
        });
        document.body.appendChild(shotBackEl);
      }
      shotBackEl.classList.remove("hidden");
    }
    function hudCinematic(on) {
      const h = window.__EPIPHANY__ && window.__EPIPHANY__.hud;
      if (h && h.setCinematic) h.setCinematic(on);
      if (typeof document !== "undefined" && document.body) document.body.classList.toggle("epiProShot", on);
    }
    function startShot(obj) {
      if (!obj || (shot && shot.dir > 0)) return;
      const fp = FP();
      const releaseFp = !!(fp && fp.isEngaged && fp.isEngaged());
      shot = { obj: obj, k: 0, dir: 1, t: 0, fov0: null, dist: 2, releaseFp: releaseFp };
      if (fp) {
        if (releaseFp && fp.setMode) fp.setMode(false);
        if (fp.setLookConsumer) fp.setLookConsumer(function () { return true; });
      }
      hudCinematic(true);
      setShotBackCue(true);
    }
    function endShot() {
      if (!shot) return false;
      if (shot.dir > 0) shot.dir = -1;
      setShotBackCue(false);
      return true;
    }
    function dismissShot() { return endShot(); }
    // Ends the shot at once (a phase change or the runtime ending under it).
    function dropShot() {
      if (!shot) return;
      const hadReleaseFp = !!shot.releaseFp;
      if (shot.fov0 !== null) { K.camera.fov = shot.fov0; K.camera.updateProjectionMatrix(); }
      const fp = FP();
      if (fp && fp.setLookConsumer) fp.setLookConsumer(null);
      setShotBackCue(false);
      hudCinematic(false);
      shot = null;
      if (hadReleaseFp && fp && fp.setMode) fp.setMode(true);
    }
    // Smooth camera pan/tilt onto the 9:00 factory wall clock after dropping the parts box at Staging.
    const CLOCK_LOOK_IN = 0.95, CLOCK_FRAME_M = 1.65;
    let clockLook = null;
    const clockStartQuat = new THREE.Quaternion();
    function visualCenterOf(obj, out) {
      if (!obj) return out;
      obj.updateWorldMatrix(true, true);
      const b = new THREE.Box3().setFromObject(obj);
      if (!b.isEmpty()) return b.getCenter(out);
      return obj.getWorldPosition(out);
    }
    function startClockLook(obj) {
      if (!obj) return;
      const fp = FP();
      const releaseFp = !!(fp && fp.isEngaged && fp.isEngaged());
      const target = visualCenterOf(obj, new THREE.Vector3());
      clockLook = { obj: obj, target: target, k: 0, fov0: null, dist: 4.5, captured: false, releaseFp: releaseFp };
      if (fp) {
        if (releaseFp && fp.setMode) fp.setMode(false);
        if (fp.setLookConsumer) fp.setLookConsumer(function () { return true; });
      }
      hudCinematic(true);
    }
    function dropClockLook() {
      if (!clockLook) return;
      const hadReleaseFp = !!clockLook.releaseFp;
      if (clockLook.fov0 !== null) { K.camera.fov = clockLook.fov0; K.camera.updateProjectionMatrix(); }
      const fp = FP();
      if (fp && fp.setLookConsumer) fp.setLookConsumer(null);
      hudCinematic(false);
      clockLook = null;
      if (hadReleaseFp && fp && fp.setMode) fp.setMode(true);
    }
    function cameraOverride(cam, dt) {
      if (clockLook && FP()) {
        const cl = clockLook;
        if (cl.fov0 === null) cl.fov0 = cam.fov;
        const p = FP().getPose();
        shotEye.set(p.eyeX, p.eyeY, p.eyeZ);
        if (!cl.captured) {
          clockStartQuat.setFromEuler(shotE.set(p.pitch, p.yaw, 0, "YXZ"));
          cl.captured = true;
        }
        cl.k = Math.min(1, cl.k + dt / CLOCK_LOOK_IN);
        if (cl.target) shotAt.copy(cl.target);
        else visualCenterOf(cl.obj, shotAt);
        shotTo.setFromRotationMatrix(shotM.lookAt(shotEye, shotAt, UP));
        cl.dist = shotEye.distanceTo(shotAt);
        const e = ease(cl.k);
        const fovTo = Math.max(14, Math.min(cl.fov0, 2 * Math.atan(CLOCK_FRAME_M / 2 / Math.max(1.2, cl.dist)) * 180 / Math.PI));
        cam.position.copy(shotEye);
        cam.quaternion.slerpQuaternions(clockStartQuat, shotTo, e);
        cam.fov = cl.fov0 + (fovTo - cl.fov0) * e;
        cam.updateProjectionMatrix();
        return true;
      }
      if (!shot || !FP()) return false;
      const s = shot;
      if (s.fov0 === null) s.fov0 = cam.fov;
      s.t += dt;
      s.k = Math.max(0, Math.min(1, s.k + s.dir * dt / (s.dir > 0 ? SHOT_IN : SHOT_OUT)));
      // From (and back to) the player's own view; the player cannot move during the shot.
      const p = FP().getPose();
      shotEye.set(p.eyeX, p.eyeY, p.eyeZ);
      shotFrom.setFromEuler(shotE.set(p.pitch, p.yaw, 0, "YXZ"));
      visualCenterOf(s.obj, shotAt);
      shotTo.setFromRotationMatrix(shotM.lookAt(shotEye, shotAt, UP));
      s.dist = shotEye.distanceTo(shotAt);
      const e = ease(s.k);
      const fovTo = Math.max(6, Math.min(s.fov0, 2 * Math.atan(FLYER_FRAME_M / 2 / s.dist) * 180 / Math.PI));
      cam.position.copy(shotEye);
      cam.quaternion.slerpQuaternions(shotFrom, shotTo, e);
      cam.fov = s.fov0 + (fovTo - s.fov0) * e;
      cam.updateProjectionMatrix();
      if (s.dir < 0 && s.k <= 0) { dropShot(); return false; }
      return true;
    }
    // Rack focus briskly onto the exact flyer plane so "ALL-HANDS MEETING" is tack-sharp as soon as the shot settles.
    function focusDistance() {
      if (clockLook) return clockLook.dist;
      if (!shot) return 2;
      const r = ease(Math.max(0, Math.min(1, shot.k / 0.45)));
      return shot.dist * (1.45 - 0.45 * r);
    }

    // ---------- The drive home, about 24 s, in the real car ----------
    // The morning lot brings the road. The player's car leaves its stall for the eastbound lane, 224 m short of the
    // stop line: 14 s at 14 m/s, then 4 s of braking to stop at the line as the signal turns red. The temperature
    // needle climbs from 8 s and the steam pours from 17 s.
    let drive = null, steam = null;
    const GAUGES = { tach: 270, speed: 270, fuel: 120, temp: 120 }; // sweep degrees (garage_car.json)
    const tempLampTex = K.canvasTex(256, 128, function (g, w, h) {
      // Glowing red backlit coolant temperature warning telltale (ISO thermometer + waves + TEMP label).
      g.fillStyle = "#3a0404"; g.fillRect(0, 0, w, h);
      const grad = g.createRadialGradient(w * 0.5, h * 0.45, 10, w * 0.5, h * 0.5, w * 0.56);
      grad.addColorStop(0, "#ff2a18"); grad.addColorStop(0.65, "#c80c06"); grad.addColorStop(1, "#5c0402");
      g.fillStyle = grad; g.fillRect(6, 6, w - 12, h - 12);
      g.strokeStyle = "#ff8578"; g.lineWidth = 3; g.strokeRect(8, 8, w - 16, h - 16);
      // Thermometer stem and bulb.
      g.fillStyle = "#fff5f0"; g.strokeStyle = "#fff5f0"; g.lineCap = "round"; g.lineWidth = 6;
      g.beginPath(); g.moveTo(80, 22); g.lineTo(80, 68); g.stroke();
      g.beginPath(); g.arc(80, 74, 10, 0, Math.PI * 2); g.fill();
      // Tick marks on thermometer stem.
      g.lineWidth = 4;
      [30, 42, 54].forEach(function (ty) { g.beginPath(); g.moveTo(86, ty); g.lineTo(100, ty); g.stroke(); });
      // Coolant waves around thermometer bulb.
      g.lineWidth = 4.5;
      [78, 94].forEach(function (wy) {
        g.beginPath();
        for (let x = 42; x <= 118; x += 4) {
          const y = wy + Math.sin((x - 42) * 0.22) * 4.5;
          if (x === 42) g.moveTo(x, y); else g.lineTo(x, y);
        }
        g.stroke();
      });
      // Crisp TEMP label on the right half of the telltale window.
      g.fillStyle = "#fff5f0"; g.font = "bold 38px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
      g.fillText("TEMP", 180, 66);
    });
    const hazardArrowTex = K.canvasTex(128, 128, function (g, w, h) {
      g.fillStyle = "#2b1602"; g.fillRect(0, 0, w, h);
      const gr = g.createRadialGradient(w / 2, h / 2, 6, w / 2, h / 2, w * 0.52);
      gr.addColorStop(0, "#ffb820"); gr.addColorStop(0.7, "#e07b08"); gr.addColorStop(1, "#4a2002");
      g.fillStyle = gr; g.fillRect(4, 4, w - 8, h - 8);
      // Glowing amber hazard triangle with inner triangle.
      g.strokeStyle = "#fff4d2"; g.lineWidth = 10; g.lineJoin = "round";
      g.beginPath(); g.moveTo(w / 2, 22); g.lineTo(w - 20, h - 22); g.lineTo(20, h - 22); g.closePath(); g.stroke();
      g.lineWidth = 6;
      g.beginPath(); g.moveTo(w / 2, 46); g.lineTo(w - 40, h - 34); g.lineTo(40, h - 34); g.closePath(); g.stroke();
    });
    function tapDriveGauge() {
      if (phase !== "drive" || !drive || !drive.ready) return false;
      sfx("sfx_caliper_tick");
      drive.gaugeTaps = (drive.gaugeTaps || 0) + 1;
      const tok = (drive.twitchTok = (drive.twitchTok || 0) + 1);
      tween(0.38, function (k) {
        if (!drive || drive.twitchTok !== tok) return;
        drive.tempTwitch = Math.sin(k * Math.PI * 3.5) * (1 - k) * 0.055;
      }, function () {
        if (drive && drive.twitchTok === tok) drive.tempTwitch = 0;
      });
      showNotice(pickNotice("drive_gauge"));
      return true;
    }
    function toggleDriveHazards() {
      if (phase !== "drive" || !drive || !drive.ready) return false;
      drive.hazards = !drive.hazards;
      drive.hazardPhase = 0;
      drive.hazardLit = drive.hazards;
      sfx("sfx_ui_keycap");
      showNotice(pickNotice(drive.hazards ? "drive_hazards_on" : "drive_hazards_off"), 2.4);
      return true;
    }
    function onDriveKeyDown(e) {
      if (!alive || phase !== "drive" || !drive || !drive.ready || e.repeat) return;
      if (document.body && (document.body.classList.contains("fpPaused") || document.body.classList.contains("fpSettingsOpen"))) return;
      if (e.code === "KeyE") { tapDriveGauge(); }
      else if (e.code === "KeyH") { toggleDriveHazards(); }
    }
    function onDrivePointerDown(e) {
      if (!alive || phase !== "drive" || !drive || !drive.ready || e.button !== 0) return;
      if (document.body && (document.body.classList.contains("fpPaused") || document.body.classList.contains("fpSettingsOpen"))) return;
      if (e.target && e.target.closest && e.target.closest("button,a,input,select,.epiDrawer")) return;
      tapDriveGauge();
    }
    if (typeof window !== "undefined") {
      window.addEventListener("keydown", onDriveKeyDown);
      window.addEventListener("pointerdown", onDrivePointerDown);
    }
    function runDrive(resume) {
      drive = { t: 0, v: CRUISE, s: 0, temp: 0.5, ready: false, tempTwitch: 0, hazards: false, hazardPhase: 0, hazardLit: false, gaugeTaps: 0 };
      enterSpace("plant_lot", function () {
        const seat = node("car_seat_eye_fl"), stand = node("car_stand_fl");
        let car = seat; while (car && car.parent && car.parent !== space.mount.root) car = car.parent;
        const path = [];
        for (let i = 0; node("plant_road_path_" + i); i++) path.push(wp("plant_road_path_" + i));
        if (!seat || !stand || !car || path.length < 2) { console.error("[prologue] the drive needs the car seat and the road path"); later(1, function () { advance("drive"); }); return; }
        const end = path[path.length - 1], dir = end.clone().sub(path[0]).setY(0).normalize();
        const stopAt = end.clone().addScaledVector(dir, -DRIVE_STOP_BACK);
        const dist = CRUISE * CRUISE_SEC + CRUISE * BRAKE_SEC / 2;
        drive.car = car; drive.dist = dist; drive.from = stopAt.clone().addScaledVector(dir, -dist); drive.dir = dir; drive.baseY = car.position.y;
        // The car's nose is its -z: turn it down the road, parented in the plant's (unrotated) frame.
        car.rotation.set(0, Math.atan2(-dir.x, -dir.z), 0);
        placeCar(0);
        drive.needles = {};
        Object.keys(GAUGES).forEach(function (k) { drive.needles[k] = node("car_gauge_" + k + "_needle"); });
        drive.steerWheel = node("steering_wheel");
        drive.steerBaseRotZ = drive.steerWheel ? drive.steerWheel.rotation.z : 0;
        drive.steerBasePosY = drive.steerWheel ? drive.steerWheel.position.y : 0;
        // Mount the unmistakable glowing red TEMP warning lamp in the unobstructed upper telltale strip above
        // the speedometer (clear of the steering-wheel rim and Roger's right thumb), plus a vibrant red-zone halo
        // directly over the coolant temperature gauge dial.
        const tempHost = drive.needles.temp && drive.needles.temp.parent;
        const speedHost = (drive.needles.speed && drive.needles.speed.parent) || tempHost;
        if (speedHost) {
          const lampMat = own(new THREE.MeshBasicMaterial({ map: tempLampTex, toneMapped: false, side: THREE.DoubleSide }));
          const lamp = new THREE.Mesh(own(new THREE.PlaneGeometry(0.046, 0.023)), lampMat);
          lamp.name = "prologue_dash_temp_lamp";
          // Centered cleanly below the top curve of the steering-wheel rim above the speedometer (100% unobstructed).
          lamp.position.set(0.012, 0.036, 0.012);
          lamp.renderOrder = 6;
          lamp.visible = false;
          speedHost.add(lamp);
          drive.tempLamp = lamp;
        }
        if (tempHost) {
          const haloMat = own(new THREE.MeshBasicMaterial({ color: 0xff2210, transparent: true, opacity: 0, depthWrite: false, toneMapped: false, side: THREE.DoubleSide }));
          const halo = new THREE.Mesh(own(new THREE.RingGeometry(0.012, 0.026, 24, 1, -Math.PI * 0.42, Math.PI * 0.72)), haloMat);
          halo.name = "prologue_dash_temp_halo";
          halo.position.set(0.002, 0.0, 0.009);
          halo.renderOrder = 6;
          halo.visible = false;
          tempHost.add(halo);
          drive.tempHalo = halo;
          const lampLight = new THREE.PointLight(0xff1e10, 0, 0.42, 2);
          lampLight.position.set(-0.04, 0.03, 0.042);
          tempHost.add(lampLight);
          drive.tempLampLight = lampLight;
        }
        // Mount dual pulsing amber dash hazard triangles clearly inside the cluster window above the speedometer.
        if (speedHost) {
          const hazMat = own(new THREE.MeshBasicMaterial({ map: hazardArrowTex, toneMapped: false, side: THREE.DoubleSide }));
          const hazGeo = own(new THREE.PlaneGeometry(0.017, 0.017));
          const hazL = new THREE.Mesh(hazGeo, hazMat);
          hazL.name = "prologue_dash_hazard_l";
          hazL.position.set(-0.058, 0.030, 0.009);
          hazL.visible = false;
          speedHost.add(hazL);
          drive.hazardL = hazL;
          const hazR = new THREE.Mesh(hazGeo, hazMat);
          hazR.name = "prologue_dash_hazard_r";
          hazR.position.set(0.058, 0.030, 0.009);
          hazR.visible = false;
          speedHost.add(hazR);
          drive.hazardR = hazR;
          const hazLight = new THREE.PointLight(0xff9a18, 0, 0.26, 2);
          hazLight.position.set(0, 0.032, 0.028);
          speedHost.add(hazLight);
          drive.hazardLight = hazLight;
        }
        car.traverse(function (o) { if (o.isMesh) (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) { if (/gw_int_gauge_(print|needle)/.test(m.name || "") && m.emissive) m.emissiveIntensity = 1; }); });
        // sitIn needs open floor at the standing spot: a strip along the road stands in for the lot's walk map.
        const sp = wp("car_stand_fl"), RC = window.EPIPHANY_FP.roomCollision;
        FP().setSpace({ collision: RC(Math.min(sp.x, end.x) - 4, sp.z - 4, Math.max(sp.x, end.x) + 4, sp.z + 4), spawn: { x: sp.x, z: sp.z, yaw: 0, pitch: 0 } });
        if (!FP().sitIn(seat, stand, { instant: true, exitKeys: false, follow: true })) console.error("[prologue] could not seat the player for the drive");
        const emitter = node("car_steam_emitter");
        if (emitter && window.EPIPHANY_CAR_STEAM) {
          steam = window.EPIPHANY_CAR_STEAM.createCarSteam(THREE, { emitter: emitter });
          steam.setIntensity(0); K.scene.add(steam.object);
        }
        if (space.mount.setSignal) space.mount.setSignal("green");
        drive.ready = true;
        later(0.3, fadeIn);
        later(12, function () { play("p_pro_gauge"); });
        later(20, function () { play("p_pro_kidding"); });
        later(23.5, function () { fadeOut(function () { advance("drive"); }); });
      }, { timeOfDay: "morning" });
    }
    function placeCar(s) {
      const d = drive, p = d.from.clone().addScaledVector(d.dir, s);
      d.car.parent.worldToLocal(p);
      const strain = smoothStep(0.68, 0.96, d.temp || 0.5);
      const roughTremor = strain * (Math.sin(d.t * 43) * 0.0018 + Math.sin(d.t * 67) * 0.0011);
      d.car.position.set(p.x, d.baseY + (d.v > 0 ? Math.sin(d.t * 17) * 0.004 * (d.v / CRUISE) : Math.sin(d.t * 31) * 0.0015) + roughTremor, p.z);
    }
    function needle(k, t) { const n = drive.needles[k]; if (n) n.rotation.z = -THREE.MathUtils.degToRad(GAUGES[k]) * t; }
    function tickDrive(dt) {
      const d = drive; if (!d.ready) return;
      d.t += dt;
      d.v = d.t < CRUISE_SEC ? CRUISE : Math.max(0, CRUISE * (1 - (d.t - CRUISE_SEC) / BRAKE_SEC));
      d.s = Math.min(d.dist, d.s + d.v * dt);
      if (d.t > 8) d.temp = Math.min(0.97, 0.5 + (d.t - 8) * 0.068);
      placeCar(d.s);
      if (space.mount.setSignal) {
        const sig = d.t < 12 ? "green" : d.t < 14.5 ? "yellow" : "red";
        if (sig !== d.signal) { d.signal = sig; space.mount.setSignal(sig); }
      }
      // Subtle steering-wheel and dash vibration as engine overheat strain climbs.
      const strain = smoothStep(0.68, 0.96, d.temp);
      if (d.steerWheel) {
        const vib = strain * (Math.sin(d.t * 37) * 0.011 + Math.sin(d.t * 59) * 0.007);
        d.steerWheel.rotation.z = d.steerBaseRotZ + vib;
        d.steerWheel.position.y = d.steerBasePosY + strain * Math.sin(d.t * 47) * 0.0014;
      }
      needle("temp", Math.max(0.05, Math.min(0.99, d.temp - (d.tempTwitch || 0))));
      needle("speed", d.v * 2.237 / 120); // mph on a 120 mph dial
      needle("tach", (d.v > 0 ? 0.12 + 0.18 * d.v / CRUISE : 0.1) + Math.sin(d.t * 23) * (0.004 + 0.010 * strain));
      needle("fuel", 0.22);
      // Punchy glowing red temperature warning lamp + coolant dial halo synced right when E Tap temp gauge appears.
      const hot = d.temp >= 0.64 || d.t >= 9.2;
      const redHeat = smoothStep(0.58, 0.90, d.temp);
      const pulse = 0.5 + 0.5 * Math.sin(d.t * 8.5);
      if (d.tempLamp) {
        d.tempLamp.visible = hot;
        if (hot) {
          d.tempLamp.material.color.setRGB(1.65 + 0.45 * pulse, 0.92 + 0.25 * pulse, 0.88 + 0.20 * pulse);
        }
      }
      if (d.tempHalo) {
        d.tempHalo.visible = hot;
        if (hot) d.tempHalo.material.opacity = (0.66 + 0.32 * pulse) * Math.max(0.75, redHeat);
      }
      if (d.tempLampLight) d.tempLampLight.intensity = hot ? (0.28 + 0.16 * pulse) * Math.max(0.75, redHeat) : 0;
      // Pulsing amber dash hazard triangles + thermal relay click when hazards are active.
      if (d.hazards) {
        d.hazardPhase = (d.hazardPhase + dt) % 0.72;
        const lit = d.hazardPhase < 0.38;
        if (lit !== d.hazardLit) {
          d.hazardLit = lit;
          sfx(lit ? "sfx_ui_keycap" : "sfx_caliper_tick");
        }
        if (d.hazardL) d.hazardL.visible = lit;
        if (d.hazardR) d.hazardR.visible = lit;
        if (d.hazardLight) d.hazardLight.intensity = lit ? 0.08 : 0;
      } else {
        if (d.hazardL) d.hazardL.visible = false;
        if (d.hazardR) d.hazardR.visible = false;
        if (d.hazardLight) d.hazardLight.intensity = 0;
      }
      if (d.t >= 17) {
        setDriveHint('<kbd>H</kbd><span>' + (d.hazards ? "Hazards ON" : "Hazards") + '</span><kbd>E</kbd><span>Tap gauge</span>');
      } else if (hot) {
        setDriveHint('<kbd>E</kbd><span>Tap temp gauge</span>');
      } else {
        setDriveHint("");
      }
      // Visible early hood-seam steam wisps the moment E Tap temp gauge appears, climbing with red-zone heat
      // and erupting into dense billowing radiator plumes as the car brakes to the red light at 17 s.
      if (steam) {
        const earlyCue = smoothStep(8.2, 9.4, d.t) * 0.34;
        const earlyWisp = smoothStep(0.74, 0.90, d.temp) * 0.44;
        const fullPlume = Math.max(0, Math.min(1, (d.t - 17) / 2.6));
        steam.setIntensity(Math.max(earlyCue, earlyWisp, fullPlume));
        steam.update(dt, ctx.camera);
      }
    }

    // Look-at thoughts here (STORY.LOOK_AT for the lot and the entrance), once per save: the crosshair rests on the
    // thing within reach, no line is playing, and 15 s have passed since the last one (the scenes are short).
    let lookId = null, lookDwell = 0;
    function tickLook(dt) {
      if (!space) return;
      const heard = (ctx.getState().prologue && ctx.getState().prologue.heard) || {};
      let hit = null;
      Object.keys(STORY.LOOK_AT).forEach(function (id) {
        const def = STORY.LOOK_AT[id];
        if (hit || heard[id] || def.space !== space.id || !!def.seated !== !!FP().isFocused()) return;
        for (let i = 0; i < def.nodes.length; i++) { const o = node(def.nodes[i]); if (o && looksAt(o, STORY.LOOK_DIST_M + (def.seated ? 30 : 0), 0.18)) { hit = id; return; } }
      });
      if (hit !== lookId) { lookId = hit; lookDwell = 0; }
      if (!lookId) return;
      lookDwell += dt;
      const busy = ctx.audio && ctx.audio.isVoicePlaying && ctx.audio.isVoicePlaying();
      if (lookDwell < STORY.LOOK_DWELL_SEC || busy || runT - lastLineAt < 15) return;
      if (K.line(lookId) === false) return;
      const st = ctx.getState(), pr = Object.assign({}, st.prologue, { heard: Object.assign({}, st.prologue.heard || {}) });
      pr.heard[lookId] = true;
      ctx.setState(Object.assign({}, st, { prologue: pr }));
      lookId = null;
    }

    K.onTick(function (dt, elapsed) {
      if (!K.isPrologue()) return;
      tickLook(dt);
      tickZones();
      tickPeople(dt);
      tickSmoke(dt);
      if (space && space.id === "plant_floor" && local.conveyor) {
        const speed = local.running ? 1 : Math.max(0, 1 - (local.winding || 0));
        const andon = local.running ? "green" : speed < 0.05 ? "red" : "yellow";
        if (local.andonCtl) {
          if (andon !== local.andonState) { local.andonState = andon; local.andonCtl.setAndon(andon); }
          const running = speed > 0.05;
          if (running !== local.lineState && local.andonCtl.setLineRunning) { local.lineState = running; local.andonCtl.setLineRunning(running); }
        } else if (local.andon) {
          local.andon[0].material.emissiveIntensity = andon === "green" ? 2.2 : 0.05;
          local.andon[1].material.emissiveIntensity = andon === "red" ? 1.6 + Math.sin(elapsed * 6) * 0.6 : 0.05;
        }
        // Ram-synchronized part ejection from Press 4's die opening down the steel chute onto the rear of the belt.
        if (speed > 0.05) {
          const ramNode = node("plant_floor_press_4_ram");
          let ramEject = false;
          if (ramNode) {
            const ry = ramNode.position.y;
            if (local.ramPrevY !== null) {
              const dy = ry - local.ramPrevY;
              if (Math.abs(dy) > 0.0004) local.ramSeenMotion = true;
              if (dy < -0.0005) local.ramFalling = true;
              else if (local.ramFalling && dy > 0.0005) {
                local.ramFalling = false;
                ramEject = true;
              }
            }
            local.ramPrevY = ry;
          }
          if (!local.ramSeenMotion) {
            local.ramFallbackT = (local.ramFallbackT || 0) + dt * speed;
            if (local.ramFallbackT >= RAM_FALLBACK_PERIOD) {
              local.ramFallbackT = 0;
              ramEject = true;
            }
          }
          if (ramEject && isPress(phase) && local.running) ejectPartFromPress();

          // Slide newly stamped brackets down the angled chute and hand them onto the rear of the conveyor belt.
          const chute = local.chuteParts || [];
          for (let i = chute.length - 1; i >= 0; i--) {
            const cp = chute[i];
            cp.t += dt * speed;
            const k = Math.min(1, cp.t / cp.dur);
            const u = k * k * 0.52 + k * 0.48;
            cp.mesh.position.lerpVectors(local.dieExit, local.beltEntry, u);
            cp.mesh.position.addScaledVector(local.convSide, cp.lat);
            const settle = k > 0.82 ? 1 - (k - 0.82) / 0.18 : 1;
            cp.mesh.rotation.order = "YXZ";
            cp.mesh.rotation.set(0, local.convBaseYaw + cp.yaw, -cp.slope * settle);
            if (k >= 1) {
              chute.splice(i, 1);
              const item = { mesh: cp.mesh, s: local.beltStartS, lat: cp.lat, yaw: cp.yaw, gap: cp.gap || 0 };
              placeBracketOnBelt(item);
              local.conveyor.unshift(item);
            }
          }

          // Advance the belt queue from front to rear so every bracket stops cleanly behind the one ahead
          // with realistic slight per-bracket spacing variance.
          const conv = local.conveyor;
          const step = BELT_SPEED * dt * speed;
          for (let i = conv.length - 1; i >= 0; i--) {
            const it = conv[i];
            const minGap = BELT_MIN_GAP + (it.gap || 0) * 0.55;
            const maxS = i === conv.length - 1 ? BELT_LEAD_STOP : conv[i + 1].s - minGap;
            if (it.s < maxS) {
              it.s = Math.min(maxS, it.s + step);
              placeBracketOnBelt(it);
            }
          }
        }

        // Drive the held pallet jack smoothly ahead of Roger along his locked haul heading (straight + wide turns)
        // while keeping the dynamic haul control hint visible.
        if (local.holdingJack && !local.jackAnimating && local.jackGroup && FP()) {
          const p = FP().getPose();
          const haulPose = { x: p.x, z: p.z, yaw: isFinite(p.haulYaw) ? p.haulYaw : p.yaw };
          const curJack = { x: local.jackGroup.position.x, z: local.jackGroup.position.z, yaw: local.jackGroup.rotation.y };
          const solved = BIOMECH.resolvePalletJackPose(haulPose, curJack, !!local.carryingBox, space && space.navField ? floorClearanceForJack : null);
          const alpha = Math.min(1, dt * 16);
          local.jackGroup.position.x += (solved.x - local.jackGroup.position.x) * alpha;
          local.jackGroup.position.y = 0;
          local.jackGroup.position.z += (solved.z - local.jackGroup.position.z) * alpha;
          local.jackGroup.rotation.y += wrapA(solved.yaw - local.jackGroup.rotation.y) * Math.min(1, dt * 14);
          let moveSpeed = 0;
          if (local.jackPrevPose && dt > 1e-4) {
            moveSpeed = Math.hypot(p.x - local.jackPrevPose.x, p.z - local.jackPrevPose.z) / dt;
          }
          local.jackPrevPose = { x: p.x, z: p.z };
          if (local.jackHandle) {
            local.jackHandle.rotation.x = 0.42 + Math.sin(runT * 7.5) * Math.min(0.03, moveSpeed * 0.015);
          }
          if (isPress(phase)) {
            setDriveHint('<kbd>W</kbd><kbd>S</kbd><span>Push &amp; Pull</span><kbd>A</kbd><kbd>D</kbd><span>Wide Turn</span>');
          }
        } else if (isPress(phase)) {
          setDriveHint("");
        }

        // Keep wall clock hands synced across press (6:00 -> 9:00) and follow (9:08) with proud non-Z-fighting second hand.
        syncWallClock(runT);
      }
      if (space && space.id === "plant_lot" && (phase === "to_car" || phase === "drive")) {
        ensureMorningLotSky(space.mount);
      }
      if (drive && phase === "drive" && space) tickDrive(dt);
    });

    // The drive home is over and the sim has opened the discovery on Saturday morning: back to the garage.
    function finish() {
      if (ctx.audio && ctx.audio.clearVoiceQueue) ctx.audio.clearVoiceQueue(true);
      FP().exitFocus();
      FP().setSpace(null);
      dispose();
      if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_garage_morning");
      if (ctx.onHandOff) ctx.onHandOff();
      fadeIn();
    }
    function dispose() {
      if (!alive) return;
      dropShot();
      dropClockLook();
      if (typeof window !== "undefined") {
        window.removeEventListener("keydown", onDriveKeyDown);
        window.removeEventListener("pointerdown", onDrivePointerDown);
      }
      alive = false; gen++; phase = null; drive = null;
      leaveSpace();
      syncItems();
      if (steam) { steam.dispose(); steam = null; }
      owned.forEach(function (x) { if (x && x.dispose) x.dispose(); });
      if (driveHintEl && driveHintEl.parentNode) { driveHintEl.parentNode.removeChild(driveHintEl); driveHintEl = null; }
      if (shotBackEl && shotBackEl.parentNode) { shotBackEl.parentNode.removeChild(shotBackEl); shotBackEl = null; }
      if (fade.parentNode) fade.parentNode.removeChild(fade);
      if (window.__EPIPHANY__ && window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view === view) delete window.__EPIPHANY__.prologue;
    }
    // E targets: the game's interactables list gets the items whose gates are open this frame.
    function syncItems() {
      const list = ctx.interactables;
      for (let i = list.length - 1; i >= 0; i--) if (list[i].prologue) list.splice(i, 1);
      if (!alive) return;
      items.forEach(function (it) {
        if (!it.when()) return;
        const m = it.mesh;
        list.push({ id: it.id, prologue: true, label: it.label, mesh: m, action: it.action, reach: it.reach,
          hitDistance: function (rc) { const h = rc.intersectObject(m, true)[0]; return h ? h.distance : Infinity; } });
      });
    }
    function update(dt, elapsed) {
      if (!alive) return;
      runT += dt;
      const list = tweens; tweens = [];
      for (let i = 0; i < list.length; i++) {
        const t = list[i]; t.t += dt; const k = Math.min(1, t.t / t.dur); t.fn(k);
        if (k >= 1) { if (t.done) t.done(); } else tweens.push(t);
      }
      for (let i = 0; i < tickers.length; i++) tickers[i](dt, elapsed);
      syncItems();
    }
    // Start at the saved phase's beginning (a new game starts at "lot").
    enterPhase(ctx.getState().prologue.phase, true);
    later(0.2, fadeIn);

    // Test hooks for the scripted runs (epi-logic's end-to-end run and tools/proofs/act1_story/prologue_run.mjs).
    const view = function () {
      const pose = FP() ? FP().getPose() : null;
      return { phase: phase, space: phase === "drive" ? "car" : space ? space.id : null, waitingFor: waitingFor(), voiceLog: voiceLog.slice(), t: Math.round(runT * 10) / 10, tweens: tweens.length, carrying: !!local.carrying, seated: !!(FP() && FP().isFocused()), moved: local.moved,
        shiftStage: local.shiftStage || null, holdingJack: !!local.holdingJack, carryingBox: !!local.carryingBox,
        beltCount: local.conveyor ? local.conveyor.length : 0, chuteCount: local.chuteParts ? local.chuteParts.length : 0,
        clockLook: clockLook ? { k: Math.round(clockLook.k * 100) / 100, dist: Math.round(clockLook.dist * 100) / 100 } : null,
        ready: { follow: !!local.followReady, envelope: !!local.envelopeReady, badge: !!local.badgeReady, bagged: !!local.bagged, talk: !!local.talkDone, speech: !!local.speech },
        people: people.map(function (g) { return g.userData.who + (g.userData.body ? "" : ":stub"); }),
        pose: pose ? { x: Math.round(pose.x * 100) / 100, z: Math.round(pose.z * 100) / 100 } : null, drive: drive ? Math.round(drive.t * 10) / 10 : null, hazards: !!(drive && drive.hazards), gaugeTaps: drive ? (drive.gaugeTaps || 0) : 0, shot: shot ? { k: Math.round(shot.k * 100) / 100, dir: shot.dir, fov: Math.round(K.camera.fov * 10) / 10 } : null };
    };
    // The anchor or zone the current step waits on, so a scripted run can say where it got stuck.
    function waitingFor() {
      switch (phase) {
        case "lot": return FP() && FP().isFocused() ? "stand up" : "plant_lot_entrance_door";
        case "locker_room": return !local.talkStarted ? "plant_entrance_locker_room_door" : !local.talkDone ? "the locker room talk" : "plant_entrance_locker";
        case "clock_in": return "plant_entrance_time_clock";
        case "press":
          if (local.shiftStage === "get_jack") return "plant_floor_pallet_jack";
          if (local.shiftStage === "lift_box") return "plant_floor_parts_box";
          if (local.shiftStage === "drop_box") return "plant_floor_staging_bay";
          if (local.shiftStage === "clock_look") return "plant_floor_wall_clock";
          return local.running ? "plant_floor_out_conveyor" : "the shift";
        case "all_hands": return local.speech ? "the all-hands" : "the break area";
        case "follow": return local.followReady ? "plant_floor_office_door" : "Dale's line";
        case "take_envelope": return local.envelopeReady ? "plant_floor_envelope" : "the office lines";
        case "return_badge": return local.badgeReady ? "plant_floor_badge_drop" : "Linda's line";
        case "walk_out": return local.standing ? "plant_floor_door_entrance" : "Dale's line";
        case "clear_locker": return local.bagged ? "plant_entrance_door_lot" : "plant_entrance_locker";
        case "to_car": return "plant_lot_car_door";
        case "drive": return "the drive";
        default: return null;
      }
    }
    window.__EPIPHANY__ = window.__EPIPHANY__ || {};
    window.__EPIPHANY__.prologue = {
      view: view,
      // Moves the state forward to a later phase (as a save made there would load) and enters it as a resume.
      jumpTo: function (id) {
        let st = ctx.getState();
        while (st.prologue.phase !== id) {
          const r = SIM.prologueAdvance(st, st.prologue.phase);
          if (!r.ok || r.handedOff) return "no_phase";
          st = r.state;
        }
        if (ctx.audio && ctx.audio.clearVoiceQueue) ctx.audio.clearVoiceQueue(true);
        if (FP().isFocused()) FP().exitFocus();
        ctx.setState(st); gen++;
        Object.keys(local).forEach(function (k) { delete local[k]; });
        enterPhase(id, true);
        return "ok";
      },
      // World position and effective visibility of named nodes in the current space, for proofs.
      inspect: function (names) {
        const out = {};
        names.forEach(function (n) {
          const o = node(n); if (!o) { out[n] = null; return; }
          let vis = true; for (let x = o; x; x = x.parent) if (!x.visible) vis = false;
          const v = wp(n); out[n] = { vis: vis, p: [v.x, v.y, v.z].map(function (q) { return Math.round(q * 1000) / 1000; }) };
        });
        const c = ctx.camera; out.camera = { p: [c.position.x, c.position.y, c.position.z].map(function (q) { return Math.round(q * 1000) / 1000; }), fov: c.fov, near: c.near };
        return out;
      },
      // Runs what E runs on that anchor, through the same gates: "ok", "not_available" or "no_item".
      interact: function (anchor) { const it = anchorItems[anchor]; if (!it) return "no_item"; if (!it.when()) return "not_available"; it.action(); return "ok"; },
      // Stands the player in a zone (or at any node, offset by dx, dz), facing along their current yaw.
      enterZone: function (name, dx, dz) { if (!node(name)) return "no_node"; const v = wp(name), p = FP().getPose(); return FP().setPose({ x: v.x + (dx || 0), z: v.z + (dz || 0), yaw: p.yaw, pitch: p.pitch }) ? "ok" : "blocked"; },
      standUp: function () { FP().exitFocus(); return "ok"; },
      // Puts the player at the nearest open spot within 1.6 m of a node, facing it, as a player walking up would.
      approach: function (name) {
        if (!node(name)) return "no_node";
        if (name === "plant_entrance_time_clock" || name === "plant_entrance_time_clock_display") {
          const cs = clockStand(0.8);
          if (FP().setPose({ x: cs.x, z: cs.z, yaw: yawTo(cs, cs.disp), pitch: 0 })) {
            const p = FP().getPose();
            FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(cs.disp.x - p.eyeX), -(cs.disp.z - p.eyeZ)), pitch: Math.atan2(cs.disp.y - p.eyeY, Math.hypot(cs.disp.x - p.eyeX, cs.disp.z - p.eyeZ)) });
            return "ok";
          }
        }
        if (name === "plant_entrance_locker" && node("plant_entrance_locker_stand")) {
          const st = wp("plant_entrance_locker_stand"), lk = wp("plant_entrance_locker");
          const ty = lk.y < 0.35 ? 1.45 : lk.y;
          if (FP().setPose({ x: st.x, z: st.z, yaw: yawTo(st, lk), pitch: 0 })) {
            const p = FP().getPose();
            FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(lk.x - p.eyeX), -(lk.z - p.eyeZ)), pitch: Math.atan2(ty - p.eyeY, Math.hypot(lk.x - p.eyeX, lk.z - p.eyeZ)) });
            return "ok";
          }
        }
        if (name === "plant_entrance_flyer") {
          const fl = visualCenterOf(local.flyer || node("plant_entrance_flyer"), new THREE.Vector3());
          // Straight-on stand spot in the open corridor so the flyer plane is parallel to the focal plane (tack-sharp).
          const sx = space && space.real ? fl.x - 1.02 : fl.x;
          const sz = space && space.real ? fl.z : fl.z + 1.02;
          if (FP().setPose({ x: sx, z: sz, yaw: yawTo({ x: sx, z: sz }, fl), pitch: 0 })) {
            const p = FP().getPose();
            FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(fl.x - p.eyeX), -(fl.z - p.eyeZ)), pitch: Math.atan2(fl.y - p.eyeY, Math.hypot(fl.x - p.eyeX, fl.z - p.eyeZ)) });
            return "ok";
          }
        }
        if (name === "plant_floor_office_door") {
          const d = wp("plant_floor_office_door");
          if (phase === "walk_out") {
            // Exited cleanly past the open office doorway onto the press floor, facing the exit doors (zero jamb/slab clip).
            const ex = wp("plant_floor_door_entrance");
            const outX = space && space.real ? d.x - 1.35 : d.x - 0.90;
            const outZ = space && space.real ? d.z - 0.50 : d.z;
            if (FP().setPose({ x: outX, z: outZ, yaw: yawTo({ x: outX, z: outZ }, ex), pitch: 0 })) return "ok";
          } else {
            // Approaching the office from the floor: stand cleanly outside the doorway opening center facing Linda's office.
            const linda = wp("plant_floor_linda");
            const inX = space && space.real ? d.x - 0.72 : d.x - 0.65;
            const inZ = space && space.real ? d.z - 0.50 : d.z;
            if (FP().setPose({ x: inX, z: inZ, yaw: yawTo({ x: inX, z: inZ }, linda), pitch: 0 })) return "ok";
          }
        }
        if (name === "plant_lot_entrance_door") {
          const doorNode = node("plant_lot_entrance_door");
          const dc = doorNode ? visualCenterOf(doorNode, new THREE.Vector3()) : wp("plant_lot_entrance_door");
          // Dedicated straight-on stand position ~1.45 m back on the concrete entry walkway centered on the
          // staff entrance door leaf so the full door, steel handle/pushbar, vision-lite window, concrete step,
          // and overhead canopy light frame cleanly like a film shot while staying inside door interact reach.
          const sx = dc.x;
          const sz = dc.z + 1.48;
          const ty = 1.32;
          if (FP().setPose({ x: sx, z: sz, yaw: yawTo({ x: sx, z: sz }, dc), pitch: 0 })) {
            const p = FP().getPose();
            FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(dc.x - p.eyeX), -(dc.z - p.eyeZ)), pitch: Math.atan2(ty - p.eyeY, Math.hypot(dc.x - p.eyeX, dc.z - p.eyeZ)) });
            return "ok";
          }
        }
        const v = wp(name);
        const ty = name === "plant_floor_pallet_jack" || name === "plant_floor_parts_box" || name === "plant_floor_staging_bay" ? 0.65 : (v.y < 0.35 ? 1.35 : v.y);
        const minR = name === "plant_floor_staging_bay" ? 1.25 : (name === "plant_floor_pallet_jack" || name === "plant_floor_parts_box" ? 0.95 : 0.35);
        const maxR = name === "plant_floor_staging_bay" ? 2.4 : (name === "plant_floor_pallet_jack" || name === "plant_floor_parts_box" ? 2.2 : 1.6);
        for (let r = minR; r <= maxR; r += 0.1) for (let i = 0; i < 24; i++) {
          const a = i / 24 * Math.PI * 2, x = v.x + Math.cos(a) * r, z = v.z + Math.sin(a) * r;
          if (FP().setPose({ x: x, z: z, yaw: Math.atan2(-(v.x - x), -(v.z - z)), pitch: 0 })) {
            const p = FP().getPose();
            FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(v.x - p.eyeX), -(v.z - p.eyeZ)), pitch: Math.atan2(ty - p.eyeY, Math.hypot(v.x - p.eyeX, v.z - p.eyeZ)) });
            return "ok";
          }
        }
        return "blocked";
      },
      // Straight-on stand point for props that have one (used by proofs).
      standPoint: function (name) {
        if (name === "plant_entrance_time_clock" || name === "plant_entrance_time_clock_display") {
          const cs = clockStand(0.8);
          return { x: cs.x, y: cs.y, z: cs.z };
        }
        if (name === "plant_entrance_locker" && node("plant_entrance_locker_stand")) {
          const st = wp("plant_entrance_locker_stand");
          return { x: st.x, y: st.y, z: st.z };
        }
        if (name === "plant_lot_entrance_door") {
          const doorNode = node("plant_lot_entrance_door");
          const dc = doorNode ? visualCenterOf(doorNode, new THREE.Vector3()) : wp("plant_lot_entrance_door");
          return { x: dc.x, y: 0, z: dc.z + 1.48 };
        }
        return null;
      },
      // Turns the player toward a node, as the player's own look would.
      lookAt: function (name) { const v = wp(name), ty = v.y < 0.35 ? 1.35 : v.y, p = FP().getPose(); FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(v.x - p.eyeX), -(v.z - p.eyeZ)), pitch: Math.atan2(ty - p.eyeY, Math.hypot(v.x - p.eyeX, v.z - p.eyeZ)) }); return "ok"; },
      tapGauge: function () { return tapDriveGauge() ? "ok" : "not_available"; },
      toggleHazards: function () { return toggleDriveHazards() ? "ok" : "not_available"; },
      dismissShot: function () { return dismissShot() ? "ok" : "not_in_shot"; },
      // Read-only live biomechanics snapshot of every visible character in the current space (for proofs & tests).
      inspectPeople: function () {
        const out = [];
        const keys = ["hips", "spine03", "spine02", "spine01", "neck01", "head", "upperleg01_l", "lowerleg01_l", "foot_l", "upperleg01_r", "lowerleg01_r", "foot_r", "upperarm01_l", "lowerarm01_l", "upperarm01_r", "lowerarm01_r"];
        for (let i = 0; i < people.length; i++) {
          const g = people[i];
          const b = g.userData.bones || {};
          const bones = {};
          let nanCount = 0;
          for (let j = 0; j < keys.length; j++) {
            const k = keys[j], bn = b[k];
            if (!bn) continue;
            const r = [bn.rotation.x, bn.rotation.y, bn.rotation.z];
            if (!isFinite(r[0]) || !isFinite(r[1]) || !isFinite(r[2])) nanCount++;
            bones[k] = r.map(function (v) { return Math.round(v * 1000) / 1000; });
          }
          const wp3 = g.getWorldPosition(new THREE.Vector3());
          out.push({
            who: g.userData.who,
            vis: isShownObj(g),
            pos: [wp3.x, wp3.y, wp3.z].map(function (v) { return Math.round(v * 1000) / 1000; }),
            yaw: Math.round(g.rotation.y * 1000) / 1000,
            walking: !!g.userData.walking,
            walkPhase: Math.round((g.userData.walkPhase || 0) * 1000) / 1000,
            walkAmp: g.userData.walk ? Math.round(g.userData.walk.amp * 1000) / 1000 : 0,
            seated: g.userData.seatY !== undefined || g.userData.who === "linda",
            activeSpeaker: local.activeSpeaker || null,
            talkBlend: Math.round((g.userData.talkBlend || 0) * 1000) / 1000,
            headYaw: Math.round((g.userData.headYaw || 0) * 1000) / 1000,
            headPitch: Math.round((g.userData.headPitch || 0) * 1000) / 1000,
            nanCount: nanCount,
            bones: bones
          });
        }
        return out;
      }
    };
    // Wayfinding (act1_wayfind.js): what the step wants the player to reach, the place's name, and the step's line
    // as the stall hint. A node with meshes is cued itself; an empty one gets its E target or a door-sized marker.
    const PHASE_TEXT = {};
    SIM.PROLOGUE_PHASES.forEach(function (ph) { PHASE_TEXT[ph.id] = ph.text; });
    function marker(name, w, h, d) {
      const o = node(name);
      if (o && meshUnder(o)) return o;
      if (hits[name]) return hits[name];
      space.marks = space.marks || {};
      if (!space.marks[name] && o) space.marks[name] = hitAt(space.props, name, w, h, d, h / 2);
      return space.marks[name] || null;
    }
    function wayTarget() {
      if (!alive || !space || !FP() || phase === "drive") return null;
      let obj = null, place = null, hintOverride = null;
      if (phase === "lot") { obj = marker("plant_lot_entrance_door", 1.0, 2.2, 0.2); place = "Plant door"; }
      else if (phase === "locker_room") {
        // The room's door until the talk starts; nothing while it runs (the player stands and listens); then the locker.
        if (!local.talkStarted) {
          const door = node("plant_entrance_men_locker_door");
          obj = door && meshUnder(door) ? door : node("plant_entrance_locker_room_zone") ? marker("plant_entrance_locker_room_zone", 1.0, 2.1, 0.2) : marker("plant_entrance_locker_room_door", 1.0, 2.1, 0.2);
          place = "Locker room";
        }
        else if (local.talkDone && !local.changing) { obj = marker("plant_entrance_locker", 0.7, 1.8, 0.7); place = "Your locker"; }
      }
      else if (phase === "clock_in") { obj = marker("plant_entrance_time_clock", 0.4, 0.5, 0.4); place = "Time clock"; }
      else if (isPress(phase)) {
        if (local.shiftStage === "load_brackets" && local.running && local.moved < PRESS_BRACKET_TARGET && local.conveyor && local.conveyor.length > 0) {
          obj = local.conveyor[local.conveyor.length - 1].mesh;
          place = "Load brackets (" + local.moved + "/" + PRESS_BRACKET_TARGET + ")";
          hintOverride = "Press E on the brackets coming off Press 4 to load the parts box.";
        } else if (local.shiftStage === "get_jack" && local.jackGroup) {
          obj = local.jackGroup;
          place = "Grab the pallet jack";
          hintOverride = "Walk over to the yellow pallet jack and press E to grab it.";
        } else if (local.shiftStage === "lift_box" && local.tubGroup) {
          obj = local.tubGroup;
          place = "Lift the parts box";
          hintOverride = "Push the pallet jack up to the filled parts box and press E to lift it.";
        } else if (local.shiftStage === "drop_box" && local.stagingGroup) {
          obj = local.stagingGroup;
          place = "Wheel box to Staging";
          hintOverride = "Wheel the parts box to the yellow Staging bay and press E to set it down.";
        }
      }
      else if (phase === "all_hands" && !local.speech && local.pallet) { obj = local.people.glen || local.pallet; place = "All-hands"; }
      else if (phase === "follow" && local.followReady) { obj = local.dale; place = "Dale"; }
      else if (phase === "take_envelope" && local.envelopeReady) { obj = local.envelope; place = "Linda's desk"; }
      else if (phase === "return_badge" && local.badgeReady) { obj = hits.plant_floor_badge_drop; place = "Linda's desk"; }
      else if (phase === "walk_out" && local.standing) {
        const leaves = ["plant_floor_entrance_door_l", "plant_floor_entrance_door_r"].map(node).filter(function (o) { return o && meshUnder(o); });
        obj = leaves.length ? leaves : marker("plant_floor_door_entrance", 1.4, 2.2, 0.3); place = "Exit door";
      }
      else if (phase === "clear_locker") {
        if (!local.bagged) { obj = marker("plant_entrance_locker", 0.7, 1.8, 0.7); place = "Your locker"; }
        else { obj = marker("plant_entrance_door_lot", 1.4, 2.2, 0.3); place = "Lot door"; }
      } else if (phase === "to_car") {
        // The whole car: the driver's door's ancestor just under the lot's root.
        let car = node("car_door_fl");
        while (car && car.parent && car.parent !== space.mount.root) car = car.parent;
        obj = car && car.parent === space.mount.root ? car : hits.plant_lot_car_door; place = "Your car";
      }
      // The car's rim on its painted body shell only: all 120 largest of its 347 meshes cost about 1 ms a frame.
      const rim = phase === "to_car" ? /^gw_car_paint$/ : null;
      // Doorway/corridor threshold waypoints + fast 2D wall-occlusion check so wayfinding chevrons route through
      // open corridor thresholds instead of bleeding through solid cinderblock walls onto BADGE IN or closed lockers.
      let waypoints = null;
      if (space && space.real && space.id === "plant_entrance") {
        if (phase === "locker_room" && !local.talkStarted) {
          waypoints = [toSpaceWorld(1.05, -11.5, 1.38), toSpaceWorld(18.75, -11.5, 1.38)];
        } else if ((phase === "locker_room" && local.talkDone) || (phase === "clear_locker" && !local.bagged)) {
          waypoints = [toSpaceWorld(1.05, -11.5, 1.38), toSpaceWorld(18.9, -11.5, 1.38), toSpaceWorld(23.14, -12.6, 1.38)];
        } else if (phase === "clock_in") {
          waypoints = [toSpaceWorld(18.75, -11.5, 1.38), toSpaceWorld(0.2, -11.5, 1.38)];
        } else if (phase === "clear_locker" && local.bagged) {
          waypoints = [toSpaceWorld(18.75, -11.5, 1.38), toSpaceWorld(0.0, -11.5, 1.38), toSpaceWorld(0.0, -4.2, 1.38)];
        }
      } else if (space && space.real && space.id === "plant_floor") {
        if (isPress(phase) && local.shiftStage === "drop_box") {
          // Guide Roger down the wide central plant aisle past Press 3 (Hector), Press 2 (Marek),
          // Press 1 (Devon), Dale's rack patrol, Coil Cradle, Crane, and Forklift to the far west Staging bay.
          waypoints = [
            toSpaceWorld(17.5, -28.8, 1.38),
            toSpaceWorld(8.0, -28.8, 1.38),
            toSpaceWorld(-2.0, -28.8, 1.38),
            toSpaceWorld(-10.5, -29.4, 1.38)
          ];
        } else if (phase === "walk_out" && local.standing) {
          waypoints = [toSpaceWorld(21.4, -19.75, 1.38)];
        }
      }
      const occFn = space && space.navField ? isSpaceLineOccluded : null;
      return obj ? { key: phase + ":" + place, obj: obj, place: place, hint: hintOverride || PHASE_TEXT[phase], rim: rim, waypoints: waypoints, isOccluded: occFn } : null;
    }
    // True while the player is in a space the game's own gates do not know: a stand-in room.
    const ownsView = function () { return alive && !!(space && !space.plant); };
    // True whenever the keycap controls card must stay hidden (any prologue phase past the initial lot walk, or any
    // active dialog, talk, speech, change fade, or scripted close-up shot).
    const blocksControlsCard = function () {
      return !alive || phase !== "lot" || !!shot || !!clockLook || !!local.changing || !!local.talkStarted || !!local.speech;
    };
    return { update: update, dispose: dispose, view: view, ownsView: ownsView, wayTarget: wayTarget, cameraOverride: cameraOverride, focusDistance: focusDistance, inShot: function () { return !!shot; }, dismissShot: dismissShot, blocksControlsCard: blocksControlsCard, isAlive: function () { return alive; } };
  }

  const API = { create: create, biomech: BIOMECH };
  if (typeof window !== "undefined") window.EPIPHANY_PROLOGUE = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})();
