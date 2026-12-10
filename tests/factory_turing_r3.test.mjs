import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

const factory3dJs = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");
const blenderPy = fs.readFileSync(path.join(ROOT, "tools/blender/factory_machines.py"), "utf8");
const platesPy = fs.readFileSync(path.join(ROOT, "tools/art/prepare_factory_plates.py"), "utf8");

function getDirSizeBytes(dirPath) {
  let total = 0;
  for (const entry of fs.readdirSync(dirPath, { withFileTypes: true })) {
    const full = path.join(dirPath, entry.name);
    if (entry.isDirectory()) total += getDirSizeBytes(full);
    else total += fs.statSync(full).size;
  }
  return total;
}

test("AGV glowing green holographic floor chevron decals are completely removed while keeping restrained chassis bumper LEDs", () => {
  assert.equal(factory3dJs.includes("agvLaserTex"), false, "factory_3d.js must NOT generate agvLaserTex holographic floor decal");
  assert.equal(/\bMAT\.agvLaser\b/.test(factory3dJs), false, "factory_3d.js must NOT reference MAT.agvLaser floor overlay");
  assert.equal(factory3dJs.includes("laserFront"), false, "factory_3d.js must NOT attach laserFront floor decal mesh to AGV");
  assert.equal(factory3dJs.includes("laserRear"), false, "factory_3d.js must NOT attach laserRear floor decal mesh to AGV");
  assert.ok(factory3dJs.includes("agvRearLed"), "AGV fallback chassis must keep subtle physical rear red brake LED");

  // Verify restrained AGV chassis emissive intensities <= 0.90 in factory_3d.js
  const barMatch = factory3dJs.match(/agvLaserBar:[\s\S]*?emissiveIntensity:\s*([0-9.]+)/);
  const rearMatch = factory3dJs.match(/agvRearLed:[\s\S]*?emissiveIntensity:\s*([0-9.]+)/);
  const domeMatch = factory3dJs.match(/agvBeaconDome:[\s\S]*?emissiveIntensity:\s*([0-9.]+)/);
  assert.ok(barMatch && parseFloat(barMatch[1]) <= 0.90, `agvLaserBar emissiveIntensity must be <= 0.90, got ${barMatch && barMatch[1]}`);
  assert.ok(rearMatch && parseFloat(rearMatch[1]) <= 0.90, `agvRearLed emissiveIntensity must be <= 0.90, got ${rearMatch && rearMatch[1]}`);
  assert.ok(domeMatch && parseFloat(domeMatch[1]) <= 0.90, `agvBeaconDome emissiveIntensity must be <= 0.90, got ${domeMatch && domeMatch[1]}`);
});

test("Smooth matte-worn industrial concrete floor, tire skid marks, chipped yellow lines & soft saw-cut joints replace bumpy plastic noise", () => {
  // Normal scale must be dropped to subtle smooth trowel finish (0.14..0.22) both initially and on WebP load
  const initNormMatch = factory3dJs.match(/floor:\s*trackMat\([\s\S]*?normalScale:\s*new THREE\.Vector2\(\s*([0-9.]+),\s*([0-9.]+)\s*\)/);
  assert.ok(initNormMatch, "MAT.floor must configure normalScale");
  const initNs = parseFloat(initNormMatch[1]);
  assert.ok(initNs >= 0.14 && initNs <= 0.22, `MAT.floor initial normalScale (${initNs}) must be in smooth trowel range 0.14..0.22`);

  const plateNormMatch = factory3dJs.match(/factory_floor_normal\.webp[\s\S]*?MAT\.floor\.normalScale\.set\(\s*([0-9.]+),\s*([0-9.]+)\s*\)/);
  assert.ok(plateNormMatch, "factory_floor_normal.webp loader must set MAT.floor.normalScale");
  const plateNs = parseFloat(plateNormMatch[1]);
  assert.ok(plateNs >= 0.14 && plateNs <= 0.22, `Loaded floor normalScale (${plateNs}) must be in smooth trowel range 0.14..0.22`);

  // Broad organic satin roughness 0.26..0.74, curved tire skid marks, shrinkage hairlines & soft saw-cut joints in prepare_factory_plates.py
  assert.ok(platesPy.includes("skid_mask"), "prepare_factory_plates.py must bake curved rubber tire skid marks");
  assert.ok(platesPy.includes("crack_mask"), "prepare_factory_plates.py must bake organic concrete shrinkage hairlines");
  assert.ok(platesPy.includes("0.26, 0.74"), "prepare_factory_plates.py must clamp smooth satin floor roughness cleanly in 0.26..0.74");

  // Chipped/scuffed yellow aisle & border stripes with concrete showing through
  assert.ok(factory3dJs.includes("yellowLineTex"), "factory_3d.js must paint chipped/scuffed yellowLineTex instead of spotless solid yellow boxes");
  assert.ok(factory3dJs.includes('globalCompositeOperation = "destination-out"'), "Yellow safety stripes must cut chipped concrete wear gaps through paint");
  assert.ok(factory3dJs.includes("conduitPatinaTex"), "Overhead conduits must carry weathered industrial patina texture");
});

test("CNC manifolds use true 3D recessed counterbored billet aluminum pockets and conveyor rollers carry per-roller patina & oil ends", () => {
  // True 3D recessed counterbore geometry builder + bright gleaming billet aluminum specs
  assert.ok(factory3dJs.includes('spec.kind === "counterbore"'), "buildMergedColoredGeo must support true 3D perforated counterbore pockets");
  const boreCount = (factory3dJs.match(/kind:\s*"counterbore"/g) || []).length;
  assert.ok(boreCount >= 30, `Expected >= 30 true 3D counterbore specs across partStage1..3, found ${boreCount}`);

  const stage1Mat = factory3dJs.match(/partStage1:\s*trackMat\([\s\S]*?roughness:\s*([0-9.]+),[\s\S]*?metalness:\s*([0-9.]+)/);
  assert.ok(stage1Mat, "MAT.partStage1 must define roughness & metalness");
  assert.ok(parseFloat(stage1Mat[1]) <= 0.18, `partStage1 roughness (${stage1Mat[1]}) must be <= 0.18 for gleaming CNC aluminum`);
  assert.ok(parseFloat(stage1Mat[2]) >= 0.93, `partStage1 metalness (${stage1Mat[2]}) must be >= 0.93`);

  // Per-roller machined wear/roughness variation via 3 patina material variant pools in factory_3d.js
  assert.ok(factory3dJs.includes("rollerWearProfiles"), "Conveyor rollers must apply multi-tier per-roller wear & roughness variation");
  assert.ok(factory3dJs.includes("rollerVariantCounts"), "Conveyor rollers must assign instances across varied steel patina pools");
});

test("factory_machines.glb exports 3D ribbed dock doors, roller oil-end patina, Haas keypad legends, braided hoses & restrained stack lights <= 3.5 MB", () => {
  const glbPath = path.join(ROOT, "assets", "factory_machines.glb");
  assert.ok(fs.existsSync(glbPath), "assets/factory_machines.glb must exist");
  const buf = fs.readFileSync(glbPath);
  const sizeMb = buf.length / (1024 * 1024);
  assert.ok(sizeMb <= 3.5, `factory_machines.glb (${sizeMb.toFixed(2)} MB) must stay <= 3.5 MB`);

  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));
  assert.ok((gltf.extensionsUsed || []).includes("KHR_draco_mesh_compression"), "GLB must use Draco compression");

  const matNames = new Set((gltf.materials || []).map((m) => m.name));
  for (const mName of [
    "mat_conv_roller",
    "mat_cnc_keypad",
    "mat_braided_hose",
    "mat_led_amber_off",
    "mat_led_red_off",
    "mat_agv_led_amber",
    "mat_agv_led_red",
    "mat_frl_blue",
    "mat_rubber_wet",
    "mat_glass_polycarb",
    "mat_wash_chamber_light"
  ]) {
    assert.ok(matNames.has(mName), `factory_machines.glb missing Round 3/4 PBR material: ${mName}`);
  }

  // Verify 3D stepped ribbed dock door geometry & open wash tunnel internals in factory_machines.py
  assert.ok(blenderPy.includes("panel_count = 8"), "prop_dock_door must sculpt 8 real 3D sectional panels");
  assert.ok(blenderPy.includes("stile_zs"), "prop_dock_door must sculpt 3D vertical steel stiles & sectional roller hinges");
  assert.ok(blenderPy.includes('uv_mode="cyl_len"'), "conv_roller must use cylindrical end-to-end UVs for bearing-oil grime");
  assert.ok(blenderPy.includes('elif uv_mode == "cyl_len":'), "_merge_tmp must actively compute cyl_len cylindrical UVs before rotation");
  assert.ok(blenderPy.includes("strip_specs"), "mach_wash must sculpt parted wet rubber strip curtain flaps at open tunnel mouths");
  assert.ok(blenderPy.includes("nx_spr in (-0.34, -0.12, 0.14)"), "mach_wash must sculpt 3 internal brass mist spray nozzles inside open chamber");

  // Verify Round 4 runtime calibrations in factory_3d.js (daylight dock glass, bright rollers, neutral silver manifolds, spindle-synced sparks)
  assert.ok(factory3dJs.includes("calibrateFactoryGlbMaterials"), "factory_3d.js must calibrate GLB materials for daylight dock glass & bright rollers");
  assert.ok(factory3dJs.includes("0xe6eff8") && factory3dJs.includes("0xcfe0f2"), "mat_glass_dock_frosted must emit cool overcast Michigan daylight");
  assert.ok(factory3dJs.includes("dockDaylight"), "Shipping dock doors must cast subtle cool daylight bounce onto dock levelers");
  assert.ok(factory3dJs.includes("m.cncCutting === true"), "CNC sparks must strictly require m.cncCutting === true during spindle contact");
  assert.ok(factory3dJs.includes("toolTipY <= 1.152"), "CNC spindle engagement must check live endmill toolTipY against workpiece surface");
  assert.ok(factory3dJs.includes("0xd8dde4"), "6061-T6 aluminum manifold exterior walls must use pure neutral silver #d8dde4");

  // Verify restrained stack-light emissive intensities <= 1.15 in factory_3d.js
  for (const key of ["lightGreen", "lightAmber", "lightRed"]) {
    const m = factory3dJs.match(new RegExp(key + ":[\\s\\S]*?emissiveIntensity:\\s*([0-9.]+)"));
    assert.ok(m && parseFloat(m[1]) <= 1.15, `${key} emissiveIntensity must be <= 1.15, got ${m && m[1]}`);
  }
});

test("Strict hygiene and dist <= 24 MiB budget hold across Turing R3 factory updates", () => {
  const selfSrc = fs.readFileSync(path.join(ROOT, "tests/factory_turing_r3.test.mjs"), "utf8");
  for (const [name, src] of [
    ["factory_3d.js", factory3dJs],
    ["tools/blender/factory_machines.py", blenderPy],
    ["tools/art/prepare_factory_plates.py", platesPy],
    ["tests/factory_turing_r3.test.mjs", selfSrc]
  ]) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
    assert.equal(/border-left\s*:/i.test(src), false, `${name} must contain ZERO border-left stripes`);
  }
  const distDir = path.join(ROOT, "dist");
  assert.ok(fs.existsSync(distDir), "dist/ must be built");
  const distMiB = getDirSizeBytes(distDir) / (1024 * 1024);
  assert.ok(distMiB <= 24.0, `dist/ (${distMiB.toFixed(2)} MiB) must stay <= 24.0 MiB`);
});
