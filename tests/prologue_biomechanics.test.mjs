import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const prologue = require("../act1_prologue.js");
const B = prologue.biomech;
const proSrc = readFileSync(new URL("../act1_prologue.js", import.meta.url), "utf8");
const floorCol = JSON.parse(readFileSync(new URL("../assets/plant_floor_collision.json", import.meta.url), "utf8"));

function clearanceAt(x, z) {
  const buf = Buffer.from(floorCol.bodyField, "base64");
  const c = Math.floor((x - floorCol.x0) / floorCol.cell);
  const r = Math.floor((z - floorCol.z0) / floorCol.cell);
  if (c < 0 || c >= floorCol.cols || r < 0 || r >= floorCol.rows) return 0;
  return buf[r * floorCol.cols + c] * floorCol.fieldStep;
}

function assertAllFinite(obj, label) {
  if (typeof obj === "number") {
    assert.ok(Number.isFinite(obj), `${label} must be finite (got ${obj})`);
    return;
  }
  if (Array.isArray(obj)) {
    obj.forEach((v, i) => assertAllFinite(v, `${label}[${i}]`));
    return;
  }
  if (obj && typeof obj === "object") {
    for (const [k, v] of Object.entries(obj)) {
      if (v !== null && typeof v !== "boolean") assertAllFinite(v, `${label}.${k}`);
    }
  }
}

test("Distance-locked stride phase advances strictly by distanceMoved / STRIDE_LEN and never skates", () => {
  assert.ok(B.STRIDE_LEN >= 1.15 && B.STRIDE_LEN <= 1.30, "stride length around 1.22 m");
  let ph = 0;
  assert.equal(B.advanceStridePhase(ph, 0), 0, "stationary character stride phase does not advance");
  assert.equal(B.advanceStridePhase(ph, -0.5), 0, "negative distance clamped to zero");
  const afterOneStride = B.advanceStridePhase(0, B.STRIDE_LEN);
  assert.ok(Math.abs(afterOneStride - Math.PI * 2) < 1e-6, "one full stride advances phase by 2*PI");
  // Incremental steps sum identically to a single distance jump.
  let inc = 0;
  for (let i = 0; i < 61; i++) inc = B.advanceStridePhase(inc, B.STRIDE_LEN / 61);
  assert.ok(Math.abs(inc - Math.PI * 2) < 1e-6, "incremental stride integration is drift-free");
});

test("Biomechanical walk pose has double-frequency pelvis bob, lateral weight shift, and axial counter-rotation", () => {
  const heelL = B.computeWalkPose(0, 1.0, 1.0);
  const midStanceL = B.computeWalkPose(Math.PI / 2, 1.0, 1.0);
  const heelR = B.computeWalkPose(Math.PI, 1.0, 1.0);
  const midStanceR = B.computeWalkPose((3 * Math.PI) / 2, 1.0, 1.0);

  // Double-frequency vertical bob: lowest (-0.036 m) at double-support heel-strike, highest (0) at mid-stance.
  assert.ok(heelL.pelvisBobY < -0.030, `left heel-strike pelvis lowest (${heelL.pelvisBobY})`);
  assert.ok(heelR.pelvisBobY < -0.030, `right heel-strike pelvis lowest (${heelR.pelvisBobY})`);
  assert.ok(Math.abs(midStanceL.pelvisBobY) < 1e-6, `left mid-stance pelvis highest (${midStanceL.pelvisBobY})`);
  assert.ok(Math.abs(midStanceR.pelvisBobY) < 1e-6, `right mid-stance pelvis highest (${midStanceR.pelvisBobY})`);

  // Single-frequency lateral pelvis shift + hip drop over stance leg.
  assert.ok(midStanceL.pelvisShiftX > 0.018, "shifts +X over left stance leg");
  assert.ok(midStanceR.pelvisShiftX < -0.018, "shifts -X over right stance leg");
  assert.ok(midStanceL.hips[2] > 0.02, "positive pelvis roll drops unsupported right hip");
  assert.ok(midStanceL.spine03[2] < -0.02, "lumbar spine counter-rolls to keep shoulders level");

  // Axial counter-rotation: pelvis yaw opposite to thoracic spine yaw, slight forward trunk lean.
  assert.ok(heelL.hips[1] < -0.05, "left hip rotates forward (-Y) at left heel-strike");
  assert.ok(heelL.spine02[1] > 0.03 && heelL.spine01[1] > 0.03, "chest counter-rotates opposite pelvis (+Y)");
  assert.ok(heelL.spine03[0] > 0.03, "slight forward trunk lean while walking");
});

test("Asymmetric leg, knee, ankle, and counter-swing arm cycle never inverts knees or hyperextends elbows", () => {
  let maxSwingKneeL = 0;
  let minKneeL = Infinity;
  let heelFootL = 0;
  let toeOffFootL = 0;
  let fwdElbowL = 0;
  let backElbowL = 0;

  for (let i = 0; i <= 72; i++) {
    const ph = (i / 72) * Math.PI * 2;
    const p = B.computeWalkPose(ph, 1.0, 1.0);
    assertAllFinite(p, `walkPose@${i}`);
    // Knee must NEVER hyperextend negative.
    assert.ok(p.l.lowerleg[0] >= 0, `left knee >= 0 at ph=${ph.toFixed(2)}`);
    assert.ok(p.r.lowerleg[0] >= 0, `right knee >= 0 at ph=${ph.toFixed(2)}`);
    // Elbow must NEVER hyperextend positive.
    assert.ok(p.l.lowerarm[0] <= 0, `left elbow <= 0 at ph=${ph.toFixed(2)}`);
    assert.ok(p.r.lowerarm[0] <= 0, `right elbow <= 0 at ph=${ph.toFixed(2)}`);
    // Arms stay clear of hips (+sgn carry angle).
    assert.ok(p.l.upperarm[2] > 0.03, "left arm outward hip clearance");
    assert.ok(p.r.upperarm[2] < -0.03, "right arm outward hip clearance");
    if (p.l.lowerleg[0] > maxSwingKneeL) maxSwingKneeL = p.l.lowerleg[0];
    if (p.l.lowerleg[0] < minKneeL) minKneeL = p.l.lowerleg[0];
  }
  const atHeel = B.computeWalkPose(0, 1.0, 1.0);
  const atMidStance = B.computeWalkPose(Math.PI / 2, 1.0, 1.0);
  const atToeOff = B.computeWalkPose(Math.PI, 1.0, 1.0);
  heelFootL = atHeel.l.foot[0];
  toeOffFootL = atToeOff.l.foot[0];
  backElbowL = atHeel.l.lowerarm[0];
  fwdElbowL = atToeOff.l.lowerarm[0];

  assert.ok(maxSwingKneeL >= 0.78 && maxSwingKneeL <= 1.05, `swing knee peaks near 0.85 rad (got ${maxSwingKneeL.toFixed(3)})`);
  assert.ok(atHeel.l.lowerleg[0] >= 0.08 && atHeel.l.lowerleg[0] <= 0.22, `heel-strike slight cushion (got ${atHeel.l.lowerleg[0].toFixed(3)})`);
  assert.ok(atMidStance.l.lowerleg[0] <= 0.10, `mid-stance nearly straight (got ${atMidStance.l.lowerleg[0].toFixed(3)})`);
  assert.ok(heelFootL < -0.10, `dorsiflexion (-X) on heel-strike (got ${heelFootL.toFixed(3)})`);
  assert.ok(toeOffFootL > 0.15, `plantarflexion (+X) on toe-off (got ${toeOffFootL.toFixed(3)})`);
  assert.ok(atToeOff.l.toe[0] < -0.15, "toes extend upward during trailing push-off");
  // Opposite-phase arm counter-swing: left leg forward (hipX < 0) => left arm back (armX > 0).
  assert.ok(atHeel.l.upperleg[0] < -0.35 && atHeel.l.upperarm[0] > 0.25, "arm swings opposite same-side leg");
  // Elbow bends MORE on forward swing than backswing.
  assert.ok(fwdElbowL < backElbowL - 0.20, `forward swing elbow (${fwdElbowL.toFixed(3)}) bends more than backswing (${backElbowL.toFixed(3)})`);
});

test("Smooth grounded turning respects MAX_TURN_RATE and wraps cleanly across +/-PI", () => {
  const res = B.stepTurn(0, Math.PI / 2, 0.05);
  assert.ok(res.yaw > 0 && res.yaw < 0.30, `never snaps 90 deg in 50ms (got ${res.yaw.toFixed(3)})`);
  assert.ok(Math.abs(res.turnRate) <= B.MAX_TURN_RATE + 1e-6, "respects MAX_TURN_RATE cap");
  // Wrapping across +/-PI takes shortest arc.
  const wrap = B.stepTurn(3.0, -3.0, 0.05);
  assert.ok(wrap.yaw > 3.0 || wrap.yaw < -2.9, "turns across PI boundary via shortest arc");
});

test("Per-character seeds produce distinct non-synced breathing and aperiodic weight shifts", () => {
  const names = ["stan", "devon", "marek", "hector", "glen", "dale", "linda"];
  const seeds = names.map((n, i) => B.hashSeed(n, i));
  assert.equal(new Set(seeds.map((s) => s.toFixed(4))).size, names.length, "unique deterministic seeds");

  const breathsAtT = seeds.map((sd) => B.computeBreathing(4.5, sd));
  const shiftsAtT = seeds.map((sd) => B.computeWeightShift(12.3, sd));
  assert.ok(new Set(breathsAtT.map((v) => v.toFixed(3))).size >= 5, "characters do not breathe in sync");
  assert.ok(new Set(shiftsAtT.map((v) => v.toFixed(3))).size >= 4, "characters do not shift weight in sync");

  // Weight shift transitions between left and right feet over a 25 s window.
  let minS = Infinity, maxS = -Infinity;
  for (let t = 0; t <= 25; t += 0.25) {
    const s = B.computeWeightShift(t, seeds[0]);
    assert.ok(Number.isFinite(s));
    if (s < minS) minS = s;
    if (s > maxS) maxS = s;
  }
  assert.ok(minS < -0.5 && maxS > 0.5, "weight shift explores both feet organically");
});

test("Speaker gaze chain, expressive speaker gestures, press cycle, and smoker cycle stay finite and anatomical", () => {
  const gaze = B.computeGazeChain(0.8, -0.25);
  assertAllFinite(gaze, "gazeChain");
  assert.ok(gaze.spineYaw > 0 && gaze.neckYaw > 0 && gaze.headYaw > 0, "gaze distributes across spine, neck, head");
  assert.ok(Math.abs(gaze.spineYaw + gaze.neckYaw + gaze.headYaw - 0.8) < 1e-6, "yaw partitions cleanly");

  for (const who of ["stan", "devon", "marek", "hector", "glen", "dale", "linda"]) {
    const g = B.computeSpeakerGesture(who, 3.7, B.hashSeed(who, 1), 1.0, { seated: who === "devon", pushK: who === "linda" ? 0.6 : 0 });
    assertAllFinite(g, `speakerGesture_${who}`);
    assert.ok(g.jaw >= 0 && g.jaw <= 0.12, `${who} jaw stays subtle`);
  }

  let sawBracket = false, sawNoBracket = false;
  for (let u = 0; u < 1; u += 0.05) {
    const pc = B.computePressCycle(u, 1);
    assertAllFinite(pc, `pressCycle@${u.toFixed(2)}`);
    assert.ok(pc.kneeX >= 0, "press operator knee never hyperextends");
    if (pc.hasBracket) sawBracket = true; else sawNoBracket = true;
  }
  assert.ok(sawBracket && sawNoBracket, "press operator retrieves and releases stamped bracket");

  let sawRaise = false, sawExhale = false, sawColdBreath = false;
  for (let t = 0; t < 7.4; t += 0.2) {
    const sm = B.computeSmokerCycle(t, 0);
    assertAllFinite(sm, `smokerCycle@${t.toFixed(1)}`);
    if (sm.raise > 0.7) sawRaise = true;
    if (sm.exhale > 0.6) sawExhale = true;
    if (sm.coldBreath) sawColdBreath = true;
  }
  assert.ok(sawRaise && sawExhale && sawColdBreath, "smoker completes drag raise, head-back exhale, and cold-air breath puff");

  // Glen uncrosses folded forearms smoothly across upperarm+lowerarm Y swing with zero X wrist twist; Linda keeps hands low & level on desk.
  const glenG = B.computeSpeakerGesture("glen", 2.4, 1.5, 1.0, {});
  assert.ok(glenG.armL[1] + glenG.elbL[1] > 0.9 && glenG.armR[1] + glenG.elbR[1] < -0.9, "Glen swings folded forearms cleanly outward along +/-Y");
  assert.equal(glenG.elbL[0], 0, "Glen left elbow avoids axial X twist");
  assert.equal(glenG.elbR[0], 0, "Glen right elbow avoids axial X twist");
  const lindaG = B.computeSpeakerGesture("linda", 2.4, 2.0, 1.0, { pushK: 0 });
  assert.ok(Math.abs(lindaG.armR[0]) < 0.12 && Math.abs(lindaG.elbR[0]) < 0.12, "Linda keeps speaking gestures poised low at desk level");
  assert.ok(lindaG.wristR[0] < -0.05 && lindaG.wristL[0] < -0.05, "Linda levels wrists cleanly above desk surface");

  // Edge inputs must never produce NaN.
  assertAllFinite(B.computeWalkPose(NaN, NaN, NaN), "walkPoseNaN");
  assertAllFinite(B.computeGazeChain(NaN, Infinity), "gazeNaN");
});

test("Grounded contact shadows, QC caliper+bracket, Dale clipboard stance, and doorway exit are wired", () => {
  assert.match(proSrc, /prologue_shadow_blob/);
  assert.match(proSrc, /prologue_coffee_cup/);
  assert.match(proSrc, /prologue_vernier_caliper/);
  assert.match(proSrc, /prologue_qc_bracket/);
  assert.match(proSrc, /dale_office:/);
  assert.match(proSrc, /ensureMorningLotSky/);
  assert.match(proSrc, /function visualCenterOf\(/);
  assert.match(proSrc, /new THREE\.Box3\(\)\.setFromObject\(obj\)/);
  assert.match(proSrc, /tub\.position\.set\(0, -0\.045, -0\.86\)/);
  assert.ok(clearanceAt(22.85, -19.15) >= 0.50, "office chairStand spot is clear of chair and jamb");
  assert.ok(clearanceAt(20.55, -19.75) >= 0.50, "walk_out office exit spot is clear of door slab and wall");
});

test("Press floor operators and new QC/rack background workers are collision-free and em-dash-free", () => {
  assert.ok(!proSrc.includes("\u2014"), "act1_prologue.js must contain zero em dashes");
  assert.match(proSrc, /qc_inspector/);
  assert.match(proSrc, /mat_handler/);
  assert.match(proSrc, /plant_floor_press_1_ram/);
  assert.match(proSrc, /plant_floor_press_2_ram/);
  assert.match(proSrc, /plant_floor_press_3_ram/);

  const spots = [
    ["press_1_op", -10.85, -33.42, 0.30],
    ["press_2_op", -3.35, -33.42, 0.30],
    ["press_3_op", 4.15, -33.42, 0.30],
    ["qc_inspector", 15.5, -44.85, 0.50],
    ["mat_handler", 24.0, -40.0, 0.50]
  ];
  for (const [label, x, z, minClear] of spots) {
    const cl = clearanceAt(x, z);
    assert.ok(cl >= minClear, `${label} (${x}, ${z}) clearance ${cl.toFixed(2)} m >= ${minClear} m`);
  }
});

test("Locker room idle and speaking poses keep elbows tucked, avoid forearm clipping, and preserve natural finger curls", () => {
  // Stan uses natural asymmetric right-led gesture (no splayed outward zombie arms).
  const stanG = B.computeSpeakerGesture("stan", 2.2, B.hashSeed("stan", 1), 1.0, {});
  assert.ok(stanG.armL[2] <= 0 && stanG.armR[2] >= 0, "Stan speaking elbows tuck inward instead of splaying outward");
  assert.ok(stanG.elbR[0] < -1.0 && stanG.elbL[0] > -0.5, "Stan gestures asymmetrically with right forearm raised and left relaxed");

  // Hector keeps elbows tucked and forearms angled inward toward midline when worried/speaking.
  const hectorG = B.computeSpeakerGesture("hector", 2.6, B.hashSeed("hector", 3), 1.0, {});
  assert.ok(hectorG.armL[2] < 0 && hectorG.armR[2] > 0, "Hector speaking upper arms stay tucked close to ribs");
  assert.ok(hectorG.elbL[1] < -0.65 && hectorG.elbR[1] > 0.45, "Hector forearms angle cleanly inward without penguin splay");

  // Seated Devon keeps left hand low near thigh while raising right forearm toward chest.
  const devonG = B.computeSpeakerGesture("devon", 1.9, B.hashSeed("devon", 0), 1.0, { seated: true });
  assert.ok(devonG.elbR[0] < devonG.elbL[0] - 0.15, "Seated Devon lifts dominant right forearm above resting left hand");

  // Marek keeps right elbow tucked and lifts cleanly for dry veteran beat.
  const marekG = B.computeSpeakerGesture("marek", 3.1, B.hashSeed("marek", 2), 1.0, {});
  assert.ok(marekG.armR[2] > 0 && marekG.elbR[0] < -0.85, "Marek speaking keeps elbow tucked and forearm raised");

  // Standing idle presets do not over-curl baked MPFB2 fingers into rigid claws, and Stan is not on overlapping crossed arms.
  assert.match(proSrc, /stan:\s*\{\s*node:\s*"worker_mechanic"[^}]*idle:\s*"hip_rest"/);
  assert.match(proSrc, /relaxed:\s*\{[\s\S]*?fingerCurl:\s*0\.0/);
});
