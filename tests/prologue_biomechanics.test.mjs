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

test("Biomechanical walk pose has smooth double-frequency pelvis bob, lateral weight shift, and axial counter-rotation", () => {
  const heelL = B.computeWalkPose(0, 1.0, 1.0);
  const midStanceL = B.computeWalkPose(Math.PI / 2, 1.0, 1.0);
  const heelR = B.computeWalkPose(Math.PI, 1.0, 1.0);
  const midStanceR = B.computeWalkPose((3 * Math.PI) / 2, 1.0, 1.0);

  // Double-frequency vertical bob: lowest (~-0.025..-0.042 m) at double-support heel-strike, highest near mid-stance.
  assert.ok(heelL.pelvisBobY < -0.020 && heelL.pelvisBobY > -0.050, `left heel-strike pelvis dips cleanly (${heelL.pelvisBobY})`);
  assert.ok(heelR.pelvisBobY < -0.020 && heelR.pelvisBobY > -0.050, `right heel-strike pelvis dips cleanly (${heelR.pelvisBobY})`);
  assert.ok(midStanceL.pelvisBobY > heelL.pelvisBobY + 0.020, `mid-stance crests smoothly above heel-strike (${midStanceL.pelvisBobY})`);
  assert.ok(midStanceR.pelvisBobY > heelR.pelvisBobY + 0.020, `right mid-stance crests smoothly above heel-strike (${midStanceR.pelvisBobY})`);

  // Single-frequency lateral pelvis shift + hip drop over stance leg.
  assert.ok(midStanceL.pelvisShiftX > 0.015, "shifts +X over left stance leg");
  assert.ok(midStanceR.pelvisShiftX < -0.015, "shifts -X over right stance leg");
  assert.ok(midStanceL.hips[2] > 0.02, "positive pelvis roll drops unsupported right hip");
  assert.ok(midStanceL.spine03[2] < -0.018, "lumbar spine counter-rolls to keep shoulders level");

  // Axial counter-rotation: pelvis yaw opposite to thoracic spine yaw, slight forward trunk lean.
  assert.ok(heelL.hips[1] < -0.05, "left hip rotates forward (-Y) at left heel-strike");
  assert.ok(heelL.spine02[1] > 0.03 && heelL.spine01[1] > 0.03, "chest counter-rotates opposite pelvis (+Y)");
  assert.ok(heelL.spine03[0] > 0.03, "slight forward trunk lean while walking");
});

test("Stance-locked 2-bone leg IK produces zero flat-stance foot skating, zero knee hyperextension, and natural arms", () => {
  let maxSwingKneeL = 0;
  let minAnatKneeL = Infinity;
  let maxFlatSlipMm = 0;
  let prevFlatZ = null;

  const N = 72;
  for (let i = 0; i <= N; i++) {
    const ph = (i / N) * Math.PI * 2;
    const u = i / N;
    const p = B.computeWalkPose(ph, 1.0, 1.0);
    assertAllFinite(p, `walkPose@${i}`);
    // True anatomical knee angle must NEVER hyperextend negative (soft >= 6 deg bend throughout stance).
    assert.ok(p.l.anatomicalKnee >= 0.10, `left anatomical knee >= 0.10 rad at ph=${ph.toFixed(2)} (got ${p.l.anatomicalKnee.toFixed(3)})`);
    assert.ok(p.r.anatomicalKnee >= 0.10, `right anatomical knee >= 0.10 rad at ph=${ph.toFixed(2)} (got ${p.r.anatomicalKnee.toFixed(3)})`);
    // Local knee rotation compensates baked MPFB2 backward thigh tilt and stays strictly >= 0.
    assert.ok(p.l.lowerleg[0] >= 0, `left knee local >= 0 at ph=${ph.toFixed(2)}`);
    assert.ok(p.r.lowerleg[0] >= 0, `right knee local >= 0 at ph=${ph.toFixed(2)}`);
    // Elbow must NEVER hyperextend positive.
    assert.ok(p.l.lowerarm[0] <= 0, `left elbow <= 0 at ph=${ph.toFixed(2)}`);
    assert.ok(p.r.lowerarm[0] <= 0, `right elbow <= 0 at ph=${ph.toFixed(2)}`);
    // Arms compensate MPFB2's baked 10 deg outward abduction instead of adding zombie splay.
    assert.ok(p.l.upperarm[2] <= 0.01 && p.l.upperarm[2] >= -0.15, `left arm avoids zombie splay (${p.l.upperarm[2].toFixed(3)})`);
    assert.ok(p.r.upperarm[2] >= -0.01 && p.r.upperarm[2] <= 0.15, `right arm avoids zombie splay (${p.r.upperarm[2].toFixed(3)})`);

    if (p.l.anatomicalKnee > maxSwingKneeL) maxSwingKneeL = p.l.anatomicalKnee;
    if (p.l.anatomicalKnee < minAnatKneeL) minAnatKneeL = p.l.anatomicalKnee;

    // Flat-foot stance (u in [0.10, 0.36]) must move backward at exact ground speed (zero foot skating).
    if (u >= 0.10 && u <= 0.36) {
      if (prevFlatZ !== null) {
        const expectedDz = -B.STRIDE_LEN / N;
        const slipMm = Math.abs((p.l.footTargetZ - prevFlatZ) - expectedDz) * 1000;
        if (slipMm > maxFlatSlipMm) maxFlatSlipMm = slipMm;
      }
      prevFlatZ = p.l.footTargetZ;
    } else {
      prevFlatZ = null;
    }
  }
  const atHeel = B.computeWalkPose(0, 1.0, 1.0);
  const atMidStance = B.computeWalkPose(Math.PI / 2, 1.0, 1.0);
  const atPushOff = B.computeWalkPose(Math.PI * 1.12, 1.0, 1.0);
  const atOppHeel = B.computeWalkPose(Math.PI, 1.0, 1.0);

  assert.ok(maxFlatSlipMm < 0.5, `flat-stance foot slip must be < 0.5 mm (got ${maxFlatSlipMm.toFixed(3)} mm)`);
  assert.ok(maxSwingKneeL >= 0.84 && maxSwingKneeL <= 1.15, `swing knee peaks near 52-60 deg (got ${(maxSwingKneeL * 180 / Math.PI).toFixed(1)} deg)`);
  assert.ok(minAnatKneeL >= 0.12 && minAnatKneeL <= 0.24, `minimum stance knee stays softly bent (got ${(minAnatKneeL * 180 / Math.PI).toFixed(1)} deg)`);
  assert.ok(atHeel.l.anatomicalKnee >= 0.12 && atHeel.l.anatomicalKnee <= 0.30, `heel-strike slight cushion (got ${atHeel.l.anatomicalKnee.toFixed(3)})`);
  assert.ok(atMidStance.l.anatomicalKnee <= 0.24, `mid-stance nearly straight without hyperextension (got ${atMidStance.l.anatomicalKnee.toFixed(3)})`);
  const heelWorldFootPitch = atHeel.l.anatomicalThigh + atHeel.l.anatomicalKnee + atHeel.l.foot[0] - B.DEFAULT_CALIB.l.shinRestPitch;
  assert.ok(heelWorldFootPitch < -0.12, `world boot dorsiflexion (-X, toe up) on heel-strike (got ${heelWorldFootPitch.toFixed(3)})`);
  assert.ok(atPushOff.l.toe[0] < -0.20, `toes extend upward during trailing push-off (got ${atPushOff.l.toe[0].toFixed(3)})`);
  // Opposite-phase arm counter-swing: left leg forward (thigh < 0) => left arm back (armX > 0).
  assert.ok(atHeel.l.anatomicalThigh < -0.28 && atHeel.l.upperarm[0] > 0.12, "arm swings opposite same-side leg");
  // Elbow bends MORE on forward swing than backswing.
  assert.ok(atOppHeel.l.lowerarm[0] < atHeel.l.lowerarm[0] - 0.18, `forward swing elbow (${atOppHeel.l.lowerarm[0].toFixed(3)}) bends more than backswing (${atHeel.l.lowerarm[0].toFixed(3)})`);
  // Carrying clipboard/coffee steadies the carrying forearm instead of swinging it backward behind hip.
  const holdPose = B.computeWalkPose(0, 1.0, 1.0, null, { holdLeft: true });
  assert.ok(holdPose.l.upperarm[0] < -0.10 && holdPose.l.lowerarm[0] < -0.35, "clipboard-carrying left arm stays steadied forward at waist");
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

  // Glen (on standing plant_manager_m) uses restrained asymmetric speaking gestures with neutral wrists; Linda keeps hands low & level on desk.
  const glenG = B.computeSpeakerGesture("glen", 2.4, 1.5, 1.0, {});
  assert.ok(glenG.elbR[0] < -0.75 && glenG.elbL[0] > -0.45, "Glen lifts dominant right forearm cleanly while left arm stays calm at his side");
  assert.ok(Math.abs(glenG.wristL[0]) < 0.08 && Math.abs(glenG.wristR[0]) < 0.08, "Glen keeps wrists neutral so cuffs and fingers stay natural");
  assert.match(proSrc, /glen:\s*\{\s*node:\s*"plant_manager_m",\s*scale:\s*1\.0,\s*idle:\s*"exec_standing"\s*\}/);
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
    ["press_1_op", -11.55, -33.34, 0.30],
    ["press_2_op", -4.05, -33.34, 0.30],
    ["press_3_op", 3.45, -33.34, 0.30],
    ["qc_inspector", 15.5, -44.85, 0.50],
    ["mat_handler", 22.82, -39.38, 0.50]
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

  // Standing idle presets keep soft natural finger curl (<= 0.20, zero rigid claws) + tucked thumbs, and Stan uses hip_rest.
  assert.match(proSrc, /stan:\s*\{\s*node:\s*"worker_mechanic"[^}]*idle:\s*"hip_rest"/);
  assert.match(proSrc, /relaxed:\s*\{[\s\S]*?fingerCurl:\s*0\.14/);
  assert.match(proSrc, /function tuckSideThumb\(/);
});

test("Pallet jack haul clearance solver keeps carried parts box clear of static full_tubs across turning arcs", () => {
  const tubFp = floorCol.footprints.plant_floor_tub;
  const fullTubs = floorCol.footprints.plant_floor_full_tubs;
  const jackClearance = (x, z) => {
    let c = clearanceAt(x, z);
    if (tubFp && x >= tubFp[0] - 0.22 && x <= tubFp[2] + 0.22 && z >= tubFp[1] - 0.22 && z <= tubFp[3] + 0.22) c = 0.60;
    if (fullTubs) c = Math.min(c, B.rectOutsideDist(x, z, fullTubs));
    return c;
  };
  // Stress test poses right next to plant_floor_full_tubs aiming directly across the static bins.
  const stressPoses = [
    { x: 20.6, z: -33.6, yaw: Math.PI + 0.42 },
    { x: 22.95, z: -33.8, yaw: Math.PI - 0.16 },
    { x: 20.3, z: -32.4, yaw: Math.PI + 0.72 },
    { x: 23.1, z: -31.8, yaw: Math.PI - 0.45 }
  ];
  const boxSamples = [
    [0, -0.86], [-0.46, -0.26], [0.46, -0.26], [-0.46, -1.46], [0.46, -1.46]
  ];
  for (const pose of stressPoses) {
    const solved = B.resolvePalletJackPose(pose, null, true, jackClearance);
    assertAllFinite(solved, "resolvedPalletJack");
    const fx = -Math.sin(solved.yaw), fz = -Math.cos(solved.yaw);
    const rx = Math.cos(solved.yaw), rz = -Math.sin(solved.yaw);
    for (const [lx, lz] of boxSamples) {
      const sx = solved.x + rx * lx - fx * lz;
      const sz = solved.z + rz * lx - fz * lz;
      const insideFullTubs = sx > fullTubs[0] && sx < fullTubs[2] && sz > fullTubs[1] && sz < fullTubs[3];
      assert.ok(!insideFullTubs, `carried box sample (${sx.toFixed(2)}, ${sz.toFixed(2)}) must never clip plant_floor_full_tubs`);
      assert.ok(jackClearance(sx, sz) >= 0.08, `carried box sample (${sx.toFixed(2)}, ${sz.toFixed(2)}) keeps floor clearance >= 0.08 m`);
    }
  }
});

test("Dale portrait clipboard palm-side grip, QC pinch/caliper, seated bench 90 deg rotation, Linda clasp, and Glen asymmetry are wired", () => {
  // Dale clipboard is portrait-oriented (0.30 m tall along +Y, 0.22 m wide along Z) with brushed steel clip at TOP (+Y) edge,
  // cradled vertically against his left forearm/ribcage with side-rail grip (zero palm-up waiter-tray hold).
  assert.match(proSrc, /clipboardPaperTex/);
  assert.match(proSrc, /BoxGeometry\(0\.007, 0\.30, 0\.22\)/);
  assert.match(proSrc, /clipBase\.position\.set\(-0\.0085, 0\.132, 0\)/);
  assert.match(proSrc, /cb\.position\.set\(-0\.111, -0\.086, 0\.093\)/);
  // QC bracket mounted cleanly in front of left thumb/fingertip pinch clear of the left palm and thumb-index web.
  assert.match(proSrc, /qcB\.position\.set\(-0\.088, -0\.130, 0\.088\)/);
  // Seated locker bench worker rotated 90 degrees (yaw = 0) across X-aligned oak slats.
  assert.match(proSrc, /const initYaw = isSeated \? 0 : Math\.atan2/);
  // Break Room crossed arms tuck elbows inward with relaxed curled fingers (zero floating drooping wrists)
  // and worker_carpenter (Hector) has upright standing posture compensation.
  assert.match(proSrc, /crossed:\s*\{[\s\S]*?fingerCurl:\s*0\.24/);
  assert.match(proSrc, /function uprightPostureFix\(/);
  // Linda has softly curled desk fingers and lifted eye contact onto Roger when speaking.
  assert.match(proSrc, /function curlLindaDeskFingers\(/);
  assert.ok(B.computeSpeakerGesture("linda", 2.4, 2.0, 1.0, { pushK: 0 }).headPitch < 0.01, "Linda lifts gaze onto Roger when speaking");
  // Glen speaking gesture is genuinely asymmetric (right hand leads higher/wider than left).
  const glenG = B.computeSpeakerGesture("glen", 2.4, 1.5, 1.0, {});
  assert.ok(glenG.armR[0] < glenG.armL[0] - 0.12, "Glen right arm leads higher than steadier left arm");
  assert.ok(Math.abs(glenG.armR[1]) > Math.abs(glenG.armL[1]) + 0.05, "Glen gestures asymmetrically in yaw");
  // Linda's envelope push reaches LOW forward across desk blotter (extending right elbow) to slide the severance envelope.
  const lindaPush = B.computeSpeakerGesture("linda", 2.4, 2.0, 0.4, { pushK: 1.0 });
  assert.ok(lindaPush.armR[0] < -0.15 && lindaPush.elbR[0] > 0.20, "Linda reaches low forward across desk blotter to slide the severance envelope");
});

test("Iter 10 Track 3 regressions: Hector neutral spine, lot walker swing ankle roll, Linda binocular vergence, QC caliper & matte clip", () => {
  // 1. Hector (worker_carpenter) uprightPostureFix keeps spine03X and kneeX strictly neutral (0.00-0.03 rad, zero swayback lean).
  assert.match(proSrc, /return \{ spine03X: 0\.0, spine02X: 0\.0, thighX: -0\.115, kneeX: 0\.0, footX: 0\.115, armX: 0\.0 \};/);

  // 2. Lot walker swing-phase ankle kinematics: clear plantarflexion in early swing and dorsiflexion into heel-strike (zero flat horizontal float).
  const calL = B.DEFAULT_CALIB.l;
  const earlySwingU = B.STANCE_FRAC + (1 - B.STANCE_FRAC) * 0.25;
  const lateSwingU = B.STANCE_FRAC + (1 - B.STANCE_FRAC) * 0.88;
  const earlySwing = B.sampleFootTrajectory(earlySwingU, B.STRIDE_LEN, calL.footLen, calL.heelLen, calL.footRestY, 1.0);
  const lateSwing = B.sampleFootTrajectory(lateSwingU, B.STRIDE_LEN, calL.footLen, calL.heelLen, calL.footRestY, 1.0);
  assert.equal(earlySwing.stance, false, "early swing is off ground");
  assert.equal(lateSwing.stance, false, "late swing is off ground");
  assert.ok(earlySwing.pitch > 0.25, `early swing retains natural toe-down plantarflexion (got ${earlySwing.pitch.toFixed(3)} rad)`);
  assert.ok(lateSwing.pitch < -0.14, `late swing dorsiflexes cleanly toward heel-strike (got ${lateSwing.pitch.toFixed(3)} rad)`);

  // 3. Linda binocular eye convergence aims left eye (-yaw) and right eye (+yaw) symmetrically onto a close centered target.
  const verg = B.computeEyeVergence([0, 0.09, 1.2], [0.03, 0.09, 0.10], [-0.03, 0.09, 0.10], { yawBias: 0, pitchBias: 0 });
  assertAllFinite(verg, "eyeVergence");
  assert.ok(verg.l[1] < -0.02 && verg.r[1] > 0.02, `binocular convergence turns left eye inward (${verg.l[1].toFixed(3)}) and right eye inward (${verg.r[1].toFixed(3)})`);
  assert.ok(Math.abs(verg.l[1] + verg.r[1]) < 1e-6, "symmetric centered target produces symmetric eye vergence");
  assertAllFinite(B.computeEyeVergence([NaN, Infinity, -1], [0.03, 0.09, 0.1], [-0.03, 0.09, 0.1]), "eyeVergenceNaN");

  // 4. Matte brushed steel clipboard clip (no fluorescent white glare), QC caliper seated in grip pad, and asymmetric walk-out stances.
  assert.match(proSrc, /clipSteel = mat\(\{ color: 0x767f88, metalness: 0\.42, roughness: 0\.62 \}\)/);
  assert.match(proSrc, /cal\.position\.set\(0\.026, -0\.136, 0\.044\)/);
  assert.match(proSrc, /walkout_shift_l:\s*\{/);
  assert.match(proSrc, /walkout_shift_r:\s*\{/);
});

test("Iter 11 Track 3 regressions: symmetric Linda binocular vergence, QC caliper grip, seated tabletop contact, and rigger clearance", () => {
  // 1. Linda binocular eye vergence removes unilateral yawBias: 0.055 skew and applies delta rotation relative to baked eyeRestL/eyeRestR.
  assert.ok(!/yawBias:\s*0\.055/.test(proSrc), "unilateral yawBias: 0.055 skew must be removed from Linda eye vergence");
  assert.match(proSrc, /eyeRestL = bones\.eye_l\.quaternion\.clone\(\)/);
  assert.match(proSrc, /eyeRestR = bones\.eye_r\.quaternion\.clone\(\)/);
  assert.match(proSrc, /who === "linda" \? \{ yawBias: 0, convergeBias: 0, pitchBias: -0\.145/);
  assert.match(proSrc, /const eyeParent = b\.eye_l\.parent \|\| head;/);
  const sym0 = B.computeEyeVergence([0, 0.03, 1.75], [0.028, 0.03, 0.07], [-0.028, 0.03, 0.07], { yawBias: 0, convergeBias: 0 });
  assert.ok(sym0.l[1] < 0 && sym0.r[1] > 0, "centered target converges left eye (-Y) and right eye (+Y) inward");
  assert.ok(Math.abs(sym0.l[1] + sym0.r[1]) < 1e-6, "zero-bias binocular vergence is strictly symmetric");
  const symBias = B.computeEyeVergence([0, 0.03, 1.75], [0.028, 0.03, 0.07], [-0.028, 0.03, 0.07], { yawBias: 0, convergeBias: 0.03 });
  assert.ok(Math.abs(symBias.l[1] + symBias.r[1]) < 1e-6, "symmetric convergeBias preserves exact left/right symmetry");

  // 2. QC Inspector Vernier caliper sits inside right thumb-and-index grip pad clear of wrist cuff (z <= 0.055, y <= -0.128).
  const calMatch = proSrc.match(/cal\.position\.set\(\s*([-0-9.]+),\s*([-0-9.]+),\s*([-0-9.]+)\s*\)/);
  assert.ok(calMatch, "attachCaliper sets explicit caliper offset");
  const [, calX, calY, calZ] = calMatch.map(Number);
  assert.ok(calY <= -0.128 && calY >= -0.160, `caliper sits distally in finger pinch clear of cuff (y=${calY})`);
  assert.ok(calZ >= 0.020 && calZ <= 0.055, `caliper sits down inside thumb-index pocket instead of floating above wrist (z=${calZ})`);
  assert.ok(calX >= 0.010 && calX <= 0.050, `caliper carriage aligns cleanly with right thumb pinch (x=${calX})`);

  // 3. Break Room seated hands: extra_e forearms lowered onto 0.750 m South table; extra_f left hand shifted clear of North table props.
  assert.match(proSrc, /whoSeated === "extra_f" \? \[-0\.52, 0\.12, 0\.06\]/);
  assert.match(proSrc, /whoSeated === "extra_f" \? \[-0\.86, 0\.06, 0\.02\]/);
  assert.match(proSrc, /:\s*\[-0\.49, -0\.10, -0\.04\]/);

  // 4. Crane rigger (mat_handler) stands cleanly on concrete aisle side clear of z = -40.20 yellow line with >= 0.50 m floor clearance & rigger grip.
  const mhMatch = proSrc.match(/const mhAt = toSpaceWorld\(\s*([-0-9.]+),\s*([-0-9.]+),\s*0\s*\)/);
  assert.ok(mhMatch, "mat_handler plant-floor spawn coordinates exist");
  const mhX = Number(mhMatch[1]), mhZ = Number(mhMatch[2]);
  assert.ok(mhZ >= -39.45, `mat_handler stands >= 0.75 m south of yellow stripe at z=-40.20 (z=${mhZ})`);
  assert.ok(clearanceAt(mhX, mhZ) >= 0.50, `mat_handler (${mhX}, ${mhZ}) floor clearance >= 0.50 m`);
  assert.match(proSrc, /else if \(opts && opts\.rigger\)|else if \(isRigger\)/);
  assert.match(proSrc, /rigger: g\.userData\.who === "mat_handler"/);
});

test("Iter 12 Track 3 regressions: press-operator bracket pinch grip, Linda hand lift, Dale clipboard curl, rigger manifest & crowd diversity", () => {
  // 1. Press 1-3 stamped brackets seat inside the right palmar thumb-and-index pinch (+X palmar, -Y distal) with 3-phalanx finger curl.
  const hbPos = proSrc.match(/hb\.name = "prologue_press_bracket"[\s\S]*?hb\.position\.set\(\s*([-0-9.]+),\s*([-0-9.]+),\s*([-0-9.]+)\s*\)/);
  assert.ok(hbPos, "pressTend mounts prologue_press_bracket with explicit palmar pinch offset");
  const [, hbX, hbY, hbZ] = hbPos.map(Number);
  assert.ok(hbX >= 0.035 && hbX <= 0.065, `press bracket sits inside right palm (+X palmar), not dorsal wrist (x=${hbX})`);
  assert.ok(hbY <= -0.120 && hbY >= -0.160, `press bracket sits distally inside finger pinch clear of wrist cuff (y=${hbY})`);
  assert.ok(hbZ >= 0.0 && hbZ <= 0.030, `press bracket sits inside thumb-finger pocket instead of floating dorsally (z=${hbZ})`);
  assert.match(proSrc, /function curlGripFingers\(/);
  assert.match(proSrc, /if \(pc\.hasBracket\)[\s\S]*?curlGripFingers\(b, "r", 0\.86, 0\.78\)/);

  // 2. Press 1-3 canonical cast continuity: devon (worker_machinist_young), marek (worker_packer), hector (worker_carpenter) stay distinct.
  assert.match(proSrc, /devon:\s*\{\s*node:\s*"worker_machinist_young"/);
  assert.match(proSrc, /marek:\s*\{\s*node:\s*"worker_packer"/);
  assert.match(proSrc, /hector:\s*\{\s*node:\s*"worker_carpenter"/);
  assert.match(proSrc, /\["devon", toSpaceWorld\(-11\.55, -33\.34, 0\), "plant_floor_press_1_ram"/);
  assert.match(proSrc, /\["marek", toSpaceWorld\(-4\.05, -33\.34, 0\), "plant_floor_press_2_ram"/);
  assert.match(proSrc, /\["hector", toSpaceWorld\(3\.45, -33\.34, 0\), "plant_floor_press_3_ram"/);

  // 3. Linda Marsh elevates left hand cleanly above right wrist/dorsum with zero finger-through-knuckle clipping.
  const lindaRest = B.computeSpeakerGesture("linda", 2.4, 2.0, 0.5, { pushK: 0 });
  assert.ok(lindaRest.armL[0] < lindaRest.armR[0] - 0.06, `Linda left upperarm elevates above right (${lindaRest.armL[0]} vs ${lindaRest.armR[0]})`);
  assert.ok(lindaRest.elbL[0] < lindaRest.elbR[0] - 0.05, `Linda left forearm elevates above right (${lindaRest.elbL[0]} vs ${lindaRest.elbR[0]})`);
  assert.match(proSrc, /upperarm01_l:\s*\[-0\.09, -0\.06, 0\.05\]/);

  // 4. Dale clipboard grip curls left index finger cleanly around side rail both in HR Office and while walking (never opens to 0.18).
  assert.match(proSrc, /function curlClipboardFingers\(/);
  assert.match(proSrc, /indexScale:\s*1\.24/);
  assert.match(proSrc, /if \(holdLeft\) curlClipboardFingers\(b, "l"\);/);

  // 5. Crane rigger (mat_handler) holds a printed HALVORSEN - RACK MANIFEST clipboard angled up toward his eyes.
  assert.match(proSrc, /function makeClipboardPaperTex\(/);
  assert.match(proSrc, /const riggerManifestTex = makeClipboardPaperTex\(/);
  assert.match(proSrc, /HALVORSEN - RACK MANIFEST/);
  assert.match(proSrc, /const paperTex = isRigger \? riggerManifestTex : clipboardPaperTex;/);
  assert.match(proSrc, /cb\.rotation\.set\(1\.522, -0\.920, -0\.288\)/);

  // 6. Break Room crowd pose variety and crossed-arm forearm separation (no duplicate dark-T-shirt crossed clones, zero fist overlap).
  assert.match(proSrc, /hands_on_hips:\s*\{/);
  assert.match(proSrc, /upperarm01_l:\s*\[-0\.40, -0\.04, -0\.07\][\s\S]*?upperarm01_r:\s*\[-0\.62, 0\.04, 0\.07\]/);
  assert.match(proSrc, /\["extra_d", -6\.22, -6\.58, false, "clasped"/);
  assert.match(proSrc, /\["extra_g", -4\.08, -6\.72, false, "hands_on_hips"/);
  assert.match(proSrc, /\["hector",\s*-5\.38, -8\.28, false, "hip_rest"/);
});

test("Iter 13 Track 3 regressions: Press 1-3 OSHA pedestal alignment & clearance, extra_f grounded cup, and Linda symmetric binocular lock", () => {
  // 1. Press 1-3 operators stand centered in front of their OSHA two-hand control pedestals (cx = px - 0.55, z = -33.34)
  // with >= 0.45 m floor clearance and tubSide = -1 so right-hand bracket drop swings outward clear of the pedestal.
  for (const [label, px] of [["press_1_devon", -11.0], ["press_2_marek", -3.5], ["press_3_hector", 4.0]]) {
    const cx = +(px - 0.55).toFixed(2);
    const cl = clearanceAt(cx, -33.34);
    assert.ok(cl >= 0.45, `${label} centered at (${cx}, -33.34) keeps floor clearance >= 0.45 m (got ${cl.toFixed(2)} m)`);
  }
  assert.match(proSrc, /\["devon", toSpaceWorld\(-11\.55, -33\.34, 0\), "plant_floor_press_1_ram", 0\.0, -1\]/);
  assert.match(proSrc, /\["marek", toSpaceWorld\(-4\.05, -33\.34, 0\), "plant_floor_press_2_ram", 0\.34, -1\]/);
  assert.match(proSrc, /\["hector", toSpaceWorld\(3\.45, -33\.34, 0\), "plant_floor_press_3_ram", 0\.67, -1\]/);

  // Two-hand palm-button run pose (u = 0.15) extends both arms squarely into the twin yellow shrouds,
  // while bracket-inspect (u = 0.66) keeps the right arm raised cleanly above the 1.188 m shroud rim.
  const palmPose = B.computePressCycle(0.15, -1);
  assert.equal(palmPose.hasBracket, false, "no bracket during two-hand palm run");
  assert.ok(palmPose.armL[0] <= -1.00 && palmPose.armR[0] <= -1.00, "both arms reach cleanly forward into twin yellow shrouds");
  assert.ok(palmPose.armL[1] < -0.10 && palmPose.armR[1] > 0.08, "both arms align symmetrically with the 0.44 m palm-button spacing");
  assert.ok(palmPose.wristL[0] > 0.30 && palmPose.wristR[0] > 0.30, "both wrists angle palms cleanly down onto the buttons");

  const inspectPose = B.computePressCycle(0.66, -1);
  assert.equal(inspectPose.hasBracket, true, "holds stamped bracket during inspect stage");
  assert.ok(inspectPose.elbR[0] <= -1.20, `right forearm lifts bracket high above 1.188 m yellow shroud rim (elbR[0]=${inspectPose.elbR[0].toFixed(3)})`);
  const turnPose = B.computePressCycle(0.84, -1);
  assert.ok(turnPose.bodyYawDelta <= -0.80, `operator turns cleanly rightward away from pedestal (bodyYawDelta=${turnPose.bodyYawDelta.toFixed(3)})`);

  // 2. Seated extra_f coffee cup grounds flush on the 0.750 m North laminate tabletop well clear of his right knuckles and shakers.
  assert.match(proSrc, /function buildCoffeeCupMesh\(/);
  assert.match(proSrc, /toSpaceWorld\(-5\.29, -9\.32, 0\.750\)/);
  assert.match(proSrc, /g\.userData\.coffeeGrounded = true;/);
  assert.match(proSrc, /if \(g\.userData\.seatedAtTable && g\.userData\.coffeeGrounded\)/);

  // 3. Linda Marsh binocular eye lock enforces identical left/right pitch and yaw across asymmetric baked eye positions
  // and full head-nod / close-camera sweeps, plus levels her baked left eyelid aperture with calm resting droop.
  assert.match(proSrc, /who === "linda" \? \{ yawBias: 0, convergeBias: 0, pitchBias: -0\.145, maxYaw: 0\.14, maxPitch: 0\.075, symmetricLock: true \}/);
  assert.match(proSrc, /if \(b\.lid_upper_l\) b\.lid_upper_l\.rotation\.set\(-0\.085 \+ lidDroop, 0, 0\);/);
  const lindaEyeL = [0.0225, 0.0281, 0.0731];
  const lindaEyeR = [-0.0337, 0.0253, 0.0697];
  const lindaOpts = { yawBias: 0, convergeBias: 0, pitchBias: -0.145, maxYaw: 0.14, maxPitch: 0.075, symmetricLock: true };
  for (const tgt of [
    [0.0, 0.04, 1.02],
    [0.18, -0.06, 0.95],
    [-0.14, 0.10, 1.10],
    [0.08, -0.18, 0.88]
  ]) {
    const v = B.computeEyeVergence(tgt, lindaEyeL, lindaEyeR, lindaOpts);
    assertAllFinite(v, "lindaSymLock");
    assert.equal(v.l[0], v.r[0], `Linda binocular pitch must match identically for target ${tgt}`);
    assert.equal(v.l[1], v.r[1], `Linda binocular yaw must match identically for target ${tgt}`);
    assert.ok(Math.abs(v.l[0]) <= 0.075 + 1e-6 && Math.abs(v.l[1]) <= 0.14 + 1e-6, "Linda eye angles respect tight anatomical clamps");
  }
});

test("Iter 14 Track 3 regressions: smoker inter-finger cigarette grip, QC thumb-web clearance, lot door approach framing, and Linda calm lids", () => {
  // 1. Smoker cigarette mounts in the distal palmar/inter-finger space between index & middle phalanges (never dorsal knuckles).
  const cigPos = proSrc.match(/cig\.name = "prologue_cigarette"[\s\S]*?cig\.position\.set\(\s*([-0-9.]+),\s*([-0-9.]+),\s*([-0-9.]+)\s*\)/);
  assert.ok(cigPos, "smoker mounts prologue_cigarette with explicit inter-finger pinch offset");
  const [, cigX, cigY, cigZ] = cigPos.map(Number);
  assert.ok(cigX >= 0.012 && cigX <= 0.030, `smoker cigarette sits in palmar/inter-finger space (+X), not dorsal (-X) (x=${cigX})`);
  assert.ok(cigY <= -0.132 && cigY >= -0.158, `smoker cigarette seats distally between index/middle phalanges clear of knuckles (y=${cigY})`);
  assert.ok(cigZ >= 0.002 && cigZ <= 0.022, `smoker cigarette centers between index & middle fingers (z=${cigZ})`);
  const cigRot = proSrc.match(/cig\.name = "prologue_cigarette"[\s\S]*?cig\.rotation\.set\(\s*([-0-9.]+),\s*([-0-9.]+),\s*([-0-9.]+)\s*\)/);
  assert.ok(cigRot, "smoker cigarette defines explicit outward orientation");
  const [, , , cigRZ] = cigRot.map(Number);
  assert.ok(cigRZ >= 1.45 && cigRZ <= 1.90, `smoker cigarette ember extends outward away from palm/knuckles (rz=${cigRZ})`);
  assert.match(proSrc, /filter\.position\.y = -0\.011;/, "cigarette filter extends inward toward palm/lips from pinch origin");
  assert.match(proSrc, /ember\.position\.y = 0\.058;/, "cigarette glowing ember sits cleanly at outer tip");
  assert.match(proSrc, /function curlSmokerFingers\(/, "dedicated inter-finger V-pinch helper wired for smoker");
  assert.match(proSrc, /curlSmokerFingers\(b, sm\.raise\);/, "smoker finger grip updates cleanly across idle and drag phases");

  // Smoker wrist supinates cleanly in idle and drag so palm faces loosely inward instead of dangling claw.
  const smIdle = B.computeSmokerCycle(0.2, 0);
  const smDrag = B.computeSmokerCycle(4.2, 0);
  assert.ok(smIdle.wristR[1] <= -0.40, `smoker idle wrist supinates cleanly (wristR[1]=${smIdle.wristR[1].toFixed(3)})`);
  assert.ok(smDrag.wristR[1] < smIdle.wristR[1] - 0.25, `smoker drag wrist turns palm further inward toward lips (${smDrag.wristR[1].toFixed(3)})`);

  // 2. QC Inspector bracket offset clears left thumb-index web and thumb tip while maintaining caliper alignment.
  const qcPos = proSrc.match(/qcB\.name = "prologue_qc_bracket"[\s\S]*?qcB\.position\.set\(\s*([-0-9.]+),\s*([-0-9.]+),\s*([-0-9.]+)\s*\)/);
  assert.ok(qcPos, "qc_inspector mounts prologue_qc_bracket with explicit offset");
  const [, qcX, qcY, qcZ] = qcPos.map(Number);
  assert.ok(qcX <= -0.080 && qcX >= -0.105, `QC bracket clears left thumb-index web outward (-X) (x=${qcX})`);
  assert.ok(qcY <= -0.124 && qcY >= -0.150, `QC bracket seats along fingertips cleanly (y=${qcY})`);
  assert.ok(qcZ >= 0.075 && qcZ <= 0.100, `QC bracket clears left thumb tip forward (+Z) (z=${qcZ})`);

  // 3. Dedicated straight-on concrete walkway approach for plant_lot_entrance_door (frames full door, handle, vision-lite window).
  const doorApproach = proSrc.match(/if \(name === "plant_lot_entrance_door"\)[\s\S]*?const sz = dc\.z \+ ([0-9.]+);/);
  assert.ok(doorApproach, "dedicated straight-on plant_lot_entrance_door approach branch exists");
  const doorBack = Number(doorApproach[1]);
  assert.ok(doorBack >= 1.25 && doorBack <= 1.75, `lot entrance door approach stands ~1.25-1.75 m back inside 2.0 m reach (got ${doorBack} m)`);

  // 4. Linda Marsh upper-eyelid resting droop (~10% calmer) preserves -0.085 left-lid leveling and symmetricLock: true.
  const droopMatch = proSrc.match(/const lidDroop = ([0-9.]+);/);
  assert.ok(droopMatch, "Linda calm upper-eyelid resting droop constant exists");
  const lidDroop = Number(droopMatch[1]);
  assert.ok(lidDroop >= 0.08 && lidDroop <= 0.18, `Linda upper-eyelid droop stays subtle and composed (got ${lidDroop})`);
  assert.match(proSrc, /if \(b\.lid_upper_r\) b\.lid_upper_r\.rotation\.set\(lidDroop, 0, 0\);/);

  // 5. Marek thumb-hole clearance, crane rigger clipboard backing grip, and extra_h flush tabletop resting hands.
  assert.match(proSrc, /hb\.position\.set\(0\.048, -0\.141, 0\.021\)/);
  assert.match(proSrc, /if \(g\.userData\.who === "mat_handler"\) \{[\s\S]*?tuckSideThumb\(bones, "l", 0\.78\)/);
  assert.match(proSrc, /whoSeated === "extra_h" \? \[-0\.46, -0\.10, -0\.04\]/);
});

test("coffee pot interaction is blocked outside the cafeteria and ignores merged static batches", () => {
  // Corridor, vestibule, outside break-room window, and doorway must all return false.
  assert.equal(B.isInsideBreakRoomLocal(0.0, -8.5), false, "main corridor is outside cafeteria");
  assert.equal(B.isInsideBreakRoomLocal(-0.85, -10.5), false, "corridor right outside break window is outside cafeteria");
  assert.equal(B.isInsideBreakRoomLocal(-1.10, -5.54), false, "break-room doorway threshold is outside cafeteria");
  assert.equal(B.isInsideBreakRoomLocal(0.0, -2.0), false, "vestibule is outside cafeteria");
  assert.equal(B.isInsideBreakRoomLocal(22.0, -11.5), false, "locker room is outside cafeteria");

  // Standing inside the cafeteria near the coffee maker counter must return true.
  assert.equal(B.isInsideBreakRoomLocal(-3.35, -9.8), true, "standing by coffee counter inside cafeteria is allowed");
  assert.equal(B.isInsideBreakRoomLocal(-2.2, -6.0), true, "standing inside cafeteria doorway interior is allowed");

  // Source guards: hitOn skips __mergedStatic batches and plant_entrance_coffee requires playerInBreakRoom().
  assert.match(proSrc, /!\(o\.userData && o\.userData\.__mergedStatic\)/, "hitOn skips merged static batch meshes");
  assert.match(proSrc, /item\("plant_entrance_coffee", "Coffee pot",[\s\S]*?playerInBreakRoom\(\)/, "coffee pot requires player inside cafeteria");
});

test("Hector clavicles reset every frame and stay anatomically clamped during speaking gestures (zero behind-back arm twist)", () => {
  // Clavicle base reset must cover .x, .y, and .z every tick so additive gestures never accumulate across frames.
  assert.match(proSrc, /b\.clavicle_l\.rotation\.x = base\.clavicle_l \? base\.clavicle_l\[0\] : 0;/);
  assert.match(proSrc, /b\.clavicle_l\.rotation\.y = base\.clavicle_l \? base\.clavicle_l\[1\] : 0;/);
  assert.match(proSrc, /b\.clavicle_r\.rotation\.y = base\.clavicle_r \? base\.clavicle_r\[1\] : 0;/);
  assert.match(proSrc, /b\.clavicle_l\.rotation\.y = BIOMECH\.clamp\(b\.clavicle_l\.rotation\.y \+ gest\.clavL\[1\], -0\.12, 0\.12\);/);
  assert.match(proSrc, /b\.clavicle_r\.rotation\.y = BIOMECH\.clamp\(b\.clavicle_r\.rotation\.y \+ gest\.clavR\[1\], -0\.12, 0\.12\);/);

  // Hector speaking gesture keeps clavicles gently protracted forward (clavL.y <= 0, clavR.y >= 0) and forearms forward.
  for (let t = 0; t < 10; t += 0.25) {
    const g = B.computeSpeakerGesture("hector", t, 1.3, 1.0, {});
    assert.ok(g.clavL[1] <= 0 && Math.abs(g.clavL[1]) <= 0.05, `hector clavL.y stays gentle forward (${g.clavL[1]})`);
    assert.ok(g.clavR[1] >= 0 && Math.abs(g.clavR[1]) <= 0.05, `hector clavR.y stays gentle forward (${g.clavR[1]})`);
    assert.ok(g.armL[0] < 0 && g.armR[0] < 0, "hector upper arms stay forward of torso");
    assert.ok(g.elbL[0] < -0.4 && g.elbR[0] < -0.6, "hector elbows stay cleanly flexed forward");
  }
});

test("Prologue dialogue engine prevents locker-room freeze and Glen all-hands stalls", () => {
  const gameSrc = readFileSync(new URL("../game.html", import.meta.url), "utf8");
  // AudioMgr emits keyed epiphany:voice-ended, ends superseded lines, and runs bounded playback watchdog.
  assert.match(gameSrc, /let voiceKey = null;/);
  assert.match(gameSrc, /function endLineIfPlaying\(\)/);
  assert.match(gameSrc, /new CustomEvent\("epiphany:voice-ended", \{ detail: \{ key: endedVoiceKey \} \}\)/);
  assert.match(gameSrc, /voiceWatchdog = GameTime\.after\(buf\.duration \+ 1\.5,/);

  // Prologue play() guards double-fire, checks detail.key, caps retries, and has per-line safety watchdog.
  assert.match(proSrc, /let settled = false;/);
  assert.match(proSrc, /if \(e && e\.detail && e\.detail\.key && e\.detail\.key !== id\) return;/);
  assert.match(proSrc, /const maxWait = Math\.max\(9\.0, Math\.min\(22\.0,/);
  assert.match(proSrc, /local\.flyerTalkCanceled = true;/);
  assert.match(proSrc, /if \(id === "locker_room" \|\| id === "all_hands" \|\| id === "take_envelope" \|\| id === "walk_out"\)/);
});
