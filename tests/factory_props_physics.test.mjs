import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const require = createRequire(import.meta.url);
const FSIM = require(path.join(ROOT, "factory_sim.js"));

const factory3dJs = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");
const factorySimJs = fs.readFileSync(path.join(ROOT, "factory_sim.js"), "utf8");
const blenderPy = fs.readFileSync(path.join(ROOT, "tools/blender/factory_machines.py"), "utf8");

function getDirSizeBytes(dirPath) {
  let total = 0;
  for (const entry of fs.readdirSync(dirPath, { withFileTypes: true })) {
    const full = path.join(dirPath, entry.name);
    if (entry.isDirectory()) total += getDirSizeBytes(full);
    else total += fs.statSync(full).size;
  }
  return total;
}

test("assets/factory_machines.glb <= 3.5 MB and exports all DSLR roller conveyor, machine pivot, and environment prop nodes", () => {
  const glbPath = path.join(ROOT, "assets", "factory_machines.glb");
  assert.ok(fs.existsSync(glbPath), "assets/factory_machines.glb must exist");

  const buf = fs.readFileSync(glbPath);
  const sizeMb = buf.length / (1024 * 1024);
  assert.ok(sizeMb > 0.2 && sizeMb <= 3.5, `factory_machines.glb (${sizeMb.toFixed(2)} MB) must be <= 3.5 MB`);

  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));
  assert.ok((gltf.extensionsUsed || []).includes("KHR_draco_mesh_compression"), "GLB must use Draco compression");

  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name));
  const requiredNodes = [
    // Galvanized Roller Conveyor & Sensors
    "mach_conveyor",
    "conv_roller",
    "prop_estop_sensor",
    // Upgraded Machine Pivots
    "cnc_spindle_z",
    "cnc_trunnion",
    "robot_jaw_l",
    "robot_jaw_r",
    "agv_lift_deck",
    // Shipping Bay & Shop-Floor Environment Props
    "prop_dock_leveler",
    "prop_dock_door",
    "prop_bollard",
    "prop_tool_cabinet",
    "prop_mesh_cage",
    "prop_pallet_stack",
    "prop_pallet_jack",
    "prop_hvac_unit",
    "prop_safety_fence",
    "prop_switchgear"
  ];
  for (const nm of requiredNodes) {
    assert.ok(nodeNames.has(nm), `factory_machines.glb missing required node: ${nm}`);
  }
});

test("Parabolic spark gravity & floor-bounce ballistics obey exact g=9.81, e=0.36, and friction=0.72", () => {
  const p = { x: 0, y: 0.05, z: 0, vx: 2.0, vy: -1.5, vz: -1.0 };
  const bounced = FSIM.stepSparkBallistics(p, 0.05, 0.02);
  assert.equal(bounced, true, "Falling spark must bounce at floor y = 0.02");
  assert.equal(p.y, 0.02, "Bounced spark must clamp cleanly at floor y = 0.02");
  const expectedVy = Math.abs(-1.5 - 9.81 * 0.05) * 0.36;
  assert.ok(Math.abs(p.vy - expectedVy) < 1e-6, `Expected rebound vy=${expectedVy}, got ${p.vy}`);
  assert.ok(Math.abs(p.vx - 2.0 * 0.72) < 1e-6, "Horizontal vx must damp by 0.72 on floor bounce");
  assert.ok(Math.abs(p.vz - (-1.0 * 0.72)) < 1e-6, "Horizontal vz must damp by 0.72 on floor bounce");
});

test("AGV trapezoidal acceleration/deceleration, inertial suspension pitch, exact wheel rotation, and scissor lift deck physics", () => {
  // Verify suspension pitch bounds & formula: clamp(-accel * 0.018, -0.04, 0.04)
  assert.ok(Math.abs(FSIM.evalAgvSuspensionPitch(1.5) - (-1.5 * 0.018)) < 1e-6, "Accel pitch must equal -accel * 0.018");
  assert.equal(FSIM.evalAgvSuspensionPitch(10.0), -0.04, "Pitch must clamp at -0.04 rad");
  assert.equal(FSIM.evalAgvSuspensionPitch(-10.0), 0.04, "Pitch must clamp at +0.04 rad");

  const f = FSIM.createStarterFactory(2);
  let sawLift = false;
  let sawPitch = false;
  let sawBraking = false;
  const agv0 = f.agvs[0];
  let prevX = agv0.x;
  let prevZ = agv0.z;
  let prevWheel = agv0.wheelAngle;

  for (let i = 0; i < 420; i++) {
    FSIM.stepAgvs(f, 0.05);
    const a = f.agvs[0];
    assert.ok(a.pitch >= -0.0401 && a.pitch <= 0.0401, `AGV pitch out of bounds: ${a.pitch}`);
    if (Math.abs(a.pitch) > 0.002) sawPitch = true;
    if (a.accel < -0.25) sawBraking = true;
    if (a.liftHeight > 0.05) sawLift = true;
    if (a.state === "driving") {
      const ds = Math.hypot(a.x - prevX, a.z - prevZ);
      const dTheta = a.wheelAngle - prevWheel;
      if (ds > 0.01) {
        const expected = ds / FSIM.AGV_WHEEL_RADIUS;
        assert.ok(Math.abs(dTheta - expected) < 0.05, `Wheel rolling dTheta (${dTheta}) must match ds/r (${expected})`);
      }
    }
    prevX = a.x;
    prevZ = a.z;
    prevWheel = a.wheelAngle;
  }
  assert.ok(sawPitch, "AGV must exhibit inertial suspension pitch during acceleration/braking");
  assert.ok(sawBraking, "AGV must smoothly decelerate into stops and 90-degree turns");
  assert.ok(sawLift, "AGV scissor lift deck must raise/lower during feeder/dock cargo transfers");
});

test("Trapezoidal 6-axis robot pick-and-place kinematics, pneumatic jaws, leak clamp dwell, and anti-overlap queue physics", () => {
  // Verify robot phases: open jaws during pick slew, closed jaws during transfer/dwell, sparks ONLY during contact dwell
  const slew = FSIM.evalRobotKinematics(0.08);
  const transfer = FSIM.evalRobotKinematics(0.42);
  const dwell = FSIM.evalRobotKinematics(0.62);
  const release = FSIM.evalRobotKinematics(0.86);
  assert.equal(slew.jawOpen, 1.0, "Gripper jaws must be open during rapid pick slew");
  assert.equal(slew.contactDwell, false, "Sparks must NOT fire during slew");
  assert.equal(transfer.jawOpen, 0.0, "Gripper jaws must stay clamped closed during arc transfer");
  assert.equal(transfer.contactDwell, false, "Sparks must NOT fire during transfer");
  assert.equal(dwell.contactDwell, true, "Contact sparks must fire ONLY during damped torque contact dwell");
  assert.equal(release.jawOpen, 1.0, "Gripper jaws must open on release/return");

  // Verify pneumatic leak clamp holds stroke = 1.0 during pressure-decay test dwell
  const leakDown = FSIM.evalLeakClampCycle(0.45);
  const leakClear = FSIM.evalLeakClampCycle(0.92);
  assert.equal(leakDown.stroke, 1.0, "Leak ram must hold full clamping stroke during pressure-decay dwell");
  assert.equal(leakDown.testing, true);
  assert.equal(leakClear.stroke, 0.0, "Leak ram must retract cleanly to clear passage");

  // Anti-overlap queue physics: blocked conveyor must space queued parts apart with zero clipping
  const f = FSIM.createEmptyFactory(2);
  FSIM.placeMachine(f, "conveyor", 2, 4, 1, { free: true, tier: 1 });
  // No machine at (3,4) -> exit is blocked! Spawn 2 parts in same tile & lane
  const idA = FSIM.stepFactory(f, 0.016, null);
  assert.ok(idA);
  // Spawn via feeder -> conveyor blocked at exit
  FSIM.placeMachine(f, "billet_feeder", 1, 4, 1, { free: true, tier: 2 });
  for (let s = 0; s < 140; s++) FSIM.stepFactory(f, 0.05, null);
  const laneParts = [];
  for (let i = 0; i < f.parts.highWater; i++) {
    if (f.parts.active[i] && f.parts.lane[i] === 0) {
      laneParts.push(f.parts.progress[i]);
    }
  }
  laneParts.sort((a, b) => a - b);
  for (let k = 1; k < laneParts.length; k++) {
    assert.ok(laneParts[k] - laneParts[k - 1] >= 0.22, `Queued parts must not overlap (>0.205m manifold length): gap=${laneParts[k] - laneParts[k - 1]}`);
  }

  // Stage 5 Mega-Line sustains 3,000+ live moving parts with deterministic median tick timing
  const mega = FSIM.createMegaLineFactory();
  for (let s = 0; s < 30; s++) FSIM.stepFactory(mega, 0.016, null);
  assert.ok(mega.parts.activeCount >= 3000, `Mega-Line must sustain >= 3,000 live parts, got ${mega.parts.activeCount}`);
  // 5-tick V8 JIT warmup before measuring median of 15 ticks (eliminates single-tick GC/CI scheduler spikes)
  for (let w = 0; w < 5; w++) FSIM.stepFactory(mega, 0.016, null);
  const tickSamples = [];
  for (let t = 0; t < 15; t++) {
    const r = FSIM.stepFactory(mega, 0.016, null);
    tickSamples.push(r.tickMs);
  }
  tickSamples.sort((a, b) => a - b);
  const medianTickMs = tickSamples[Math.floor(tickSamples.length / 2)];
  const maxMedianMs = process.env.CI ? 8.0 : 6.0;
  assert.ok(
    medianTickMs < maxMedianMs,
    `Mega-Line median sim tick (${medianTickMs.toFixed(3)} ms over 15 ticks) must be < ${maxMedianMs.toFixed(1)} ms`
  );
});

test("Zero glowing cyan conveyor rails, live spinning rollers, and strict hygiene (zero em dashes, zero border-left, American English, dist <= 26M)", () => {
  assert.equal(factory3dJs.includes("convInstMag"), false, "factory_3d.js must NOT render glowing cyan convInstMag rails");
  assert.equal(factory3dJs.includes("magRail"), false, "factory_3d.js must NOT define glowing magRail material");
  assert.ok(factory3dJs.includes("updateSpinningConveyorRollers"), "factory_3d.js must spin brushed-steel rollers live");
  assert.ok(factory3dJs.includes('createInstancedGlbBatches("mach_conveyor"'), "factory_3d.js must instance galvanized mach_conveyor");
  assert.ok(factory3dJs.includes('createInstancedGlbBatches("conv_roller"'), "factory_3d.js must instance spinning conv_roller");
  assert.ok(factory3dJs.includes('placeEnvProp("prop_dock_leveler"'), "factory_3d.js must place recessed dock levelers");
  assert.ok(factory3dJs.includes('placeEnvProp("prop_tool_cabinet"'), "factory_3d.js must place rolling tool cabinets");
  assert.ok(factory3dJs.includes('placeEnvProp("prop_mesh_cage"'), "factory_3d.js must place galvanized wire-mesh cages");

  const britRegex = new RegExp(
    [
      "col" + "our",
      "cen" + "tre",
      "\\bgr" + "ey\\b",
      "def" + "ence",
      "behav" + "iour",
      "fav" + "our",
      "arm" + "our",
      "trav" + "elled",
      "can" + "celled",
      "organ" + "is(e|ing|ation)",
      "real" + "is(e|ing)",
      "anal" + "ys(e|ing)\\b",
      "lic" + "ence",
      "neigh" + "bour",
      "hon" + "our"
    ].join("|"),
    "i"
  );
  const selfSrc = fs.readFileSync(path.join(ROOT, "tests/factory_props_physics.test.mjs"), "utf8");
  for (const [name, src] of [
    ["factory_3d.js", factory3dJs],
    ["factory_sim.js", factorySimJs],
    ["tools/blender/factory_machines.py", blenderPy],
    ["tests/factory_props_physics.test.mjs", selfSrc]
  ]) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
    assert.equal(/border-left\s*:/i.test(src), false, `${name} must contain ZERO border-left stripes`);
    assert.equal(britRegex.test(src), false, `${name} must use American English only`);
  }

  const distDir = path.join(ROOT, "dist");
  assert.ok(fs.existsSync(distDir), "dist/ must be built");
  const distMb = getDirSizeBytes(distDir) / (1024 * 1024);
  assert.ok(distMb <= 26.0, `dist/ (${distMb.toFixed(2)} MB) must stay <= 26 MB`);
});
