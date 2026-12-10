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

  // Broad organic clear-epoxy satin roughness 0.20..0.65, curved tire skid marks, shrinkage hairlines & soft saw-cut joints in prepare_factory_plates.py
  assert.ok(platesPy.includes("skid_mask"), "prepare_factory_plates.py must bake curved rubber tire skid marks");
  assert.ok(platesPy.includes("crack_mask"), "prepare_factory_plates.py must bake organic concrete shrinkage hairlines");
  assert.ok(platesPy.includes("0.20, 0.65"), "prepare_factory_plates.py must clamp glossy-satin clear-epoxy floor roughness cleanly in 0.20..0.65");
  assert.ok(factory3dJs.includes("envMapIntensity: 1.78"), "MAT.floor must boost glossy-satin envMapIntensity for realistic dock/LED floor reflections");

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

  // Per-roller machined wear/roughness variation via 3 distinct real-world surface-history pools with anti-adjacency in factory_3d.js
  assert.ok(factory3dJs.includes("rollerWearProfiles"), "Conveyor rollers must apply multi-tier per-roller wear & roughness variation");
  assert.ok(factory3dJs.includes("rollerVariantCounts"), "Conveyor rollers must assign instances across varied steel patina pools");
  assert.ok(factory3dJs.includes("rollerPoolMaps"), "Conveyor rollers must build 3 distinct wear-history PBR texture pools (A/B/C)");
  assert.ok(factory3dJs.includes("prevRollerVIdx"), "Conveyor rollers must prevent identical wear pools on adjacent rollers");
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
    "mat_pvc_curtain",
    "mat_fanuc_orange_scuffed",
    "mat_rubber_bumper_scuffed",
    "mat_glass_polycarb",
    "mat_wash_chamber_light"
  ]) {
    assert.ok(matNames.has(mName), `factory_machines.glb missing Round 3/4/5 PBR material: ${mName}`);
  }

  // Verify Cycles-baked vertex-color AO (COLOR_0) is exported on hero props & machines (bollards, gantry palletizer, AGV)
  const meshesWithColor0 = (gltf.meshes || []).filter((m) =>
    (m.primitives || []).some((p) => p.attributes && p.attributes.COLOR_0 !== undefined)
  );
  assert.ok(meshesWithColor0.length >= 6, `Expected >= 6 Cycles-AO baked meshes with COLOR_0, found ${meshesWithColor0.length}`);

  // Verify 3D stepped ribbed dock door geometry, draped translucent PVC wash curtains, un-mirrored cartons, 3D swarf & silky stainless in factory_machines.py
  assert.ok(blenderPy.includes("panel_count = 8"), "prop_dock_door must sculpt 8 real 3D sectional panels");
  assert.ok(blenderPy.includes("stile_zs"), "prop_dock_door must sculpt 3D vertical steel stiles & sectional roller hinges");
  assert.ok(blenderPy.includes('uv_mode="cyl_len"'), "conv_roller must use cylindrical end-to-end UVs for bearing-oil grime");
  assert.ok(blenderPy.includes('elif uv_mode == "cyl_len":'), "_merge_tmp must actively compute cyl_len cylindrical UVs before rotation");
  assert.ok(blenderPy.includes("strip_specs"), "mach_wash must sculpt vertical gravity-draped PVC wash strip curtains at tunnel mouths");
  assert.ok(blenderPy.includes("def add_pvc_strip"), "IndustrialMeshBuilder must sculpt gravity-draped ribbed PVC strips with 4cm bottom bend");
  assert.ok(blenderPy.includes("def add_swarf_curl"), "IndustrialMeshBuilder must scatter real 3D coiled aluminum swarf curls inside CNC");
  assert.ok(blenderPy.includes("def bake_cycles_ao_vertex_colors"), "factory_machines.py must bake real Cycles AO into hero prop vertex colors");
  assert.ok(blenderPy.includes("normal_strength=0.14"), "mat_stainless_patina must use silky 0.14 normal strength with zero fine stipple");
  assert.ok(blenderPy.includes("nx_spr in (-0.34, -0.12, 0.14)"), "mach_wash must sculpt 3 internal brass mist spray nozzles inside open chamber");

  // Verify Round 4/5 runtime calibrations in factory_3d.js (daylight dock glass, translucent PVC curtains, silky stainless, bright rollers, neutral manifolds, spindle-synced sparks)
  assert.ok(factory3dJs.includes("calibrateFactoryGlbMaterials"), "factory_3d.js must calibrate GLB materials for daylight dock glass & bright rollers");
  assert.ok(factory3dJs.includes("pvc_curtain") && factory3dJs.includes("m.opacity = 0.38"), "factory_3d.js must calibrate smooth translucent PVC curtains at opacity 0.38");
  assert.ok(factory3dJs.includes("0xe6eff8") && factory3dJs.includes("0xcfe0f2"), "mat_glass_dock_frosted must emit cool overcast Michigan daylight");
  assert.ok(factory3dJs.includes("dockDaylight"), "Shipping dock doors must cast cool daylight bounce onto dock levelers & epoxy floor");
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

test("Round 6 integrates real CC0 Poly Haven photogrammetry props, cool 316 stainless steel wash cabinet, and clean BLEND PVC strip curtains", () => {
  const glbPath = path.join(ROOT, "assets", "factory_machines.glb");
  const buf = fs.readFileSync(glbPath);
  const sizeMb = buf.length / (1024 * 1024);
  assert.ok(sizeMb <= 3.5, `factory_machines.glb (${sizeMb.toFixed(2)} MB) must stay <= 3.5 MB`);

  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));
  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name));
  for (const nm of [
    "prop_tool_cabinet",
    "prop_switchgear",
    "prop_pallet_stack",
    "agv_cargo_pallet",
    "prop_pallet_jack",
    "prop_hand_truck"
  ]) {
    assert.ok(nodeNames.has(nm), `factory_machines.glb missing Round 6 prop node: ${nm}`);
  }

  const matsByName = new Map((gltf.materials || []).map((m) => [m.name, m]));
  for (const mName of [
    "mat_ph_metal_tool_chest",
    "mat_ph_tool_cart",
    "mat_ph_power_box_01",
    "mat_ph_hand_truck",
    "mat_carton_a",
    "mat_carton_b",
    "mat_carton_c",
    "mat_carton_d"
  ]) {
    const m = matsByName.get(mName);
    assert.ok(m, `factory_machines.glb missing CC0 Poly Haven material: ${mName}`);
    assert.ok(m.pbrMetallicRoughness && m.pbrMetallicRoughness.baseColorTexture, `${mName} must export baseColorTexture`);
    assert.ok(m.pbrMetallicRoughness && m.pbrMetallicRoughness.metallicRoughnessTexture, `${mName} must export metallicRoughnessTexture`);
    assert.ok(m.normalTexture, `${mName} must export normalTexture`);
  }

  // Clean solid-alpha BLEND PVC curtain (zero alphaCutoff/MASK stair-stepping)
  const pvcMat = matsByName.get("mat_pvc_curtain");
  assert.ok(pvcMat, "mat_pvc_curtain must exist");
  assert.equal(pvcMat.alphaMode, "BLEND", "mat_pvc_curtain must export alphaMode BLEND");
  assert.equal(pvcMat.alphaCutoff, undefined, "mat_pvc_curtain must NOT use alphaCutoff masking");
  assert.ok(factory3dJs.includes("m.alphaTest = 0.0"), "factory_3d.js must keep m.alphaTest = 0.0 on PVC curtain");

  // Cool-neutral 316 brushed stainless steel (#bfc6cc, metalness 0.90, roughness 0.28, zero olive-brown tint)
  assert.ok(blenderPy.includes("#bfc6cc"), "factory_machines.py must target cool-neutral 316 stainless #bfc6cc");
  assert.equal(blenderPy.includes("weld_tint"), false, "mat_stainless_patina must NOT add warm olive-brown weld_tint");
  assert.ok(factory3dJs.includes('placeEnvProp("prop_hand_truck"'), "factory_3d.js must place real scanned prop_hand_truck beside dock walls");

  // Verify prop_hand_truck maintains >= 0.25m clearance from AGV corridors on both Starter Shop and Stage 5 Mega-Line
  function boxToSegClear(box, ax, az, bx, bz, agvHalfW) {
    const steps = Math.max(8, Math.ceil(Math.hypot(bx - ax, bz - az) / 0.15));
    let minC = Infinity;
    for (let s = 0; s <= steps; s++) {
      const t = s / steps;
      const x = ax + (bx - ax) * t;
      const z = az + (bz - az) * t;
      const dx = Math.max(box.minX - x, 0, x - box.maxX);
      const dz = Math.max(box.minZ - z, 0, z - box.maxZ);
      minC = Math.min(minC, Math.hypot(dx, dz) - agvHalfW);
    }
    return minC;
  }

  for (const f of [FSIM.createStarterFactory(2), FSIM.createMegaLineFactory()]) {
    FSIM.rebuildAgvFleet(f);
    const W = f.width;
    const H = f.height;
    const dockCount = H >= 18 ? 3 : 2;
    const dockPositions = [];
    for (let d = 0; d < dockCount; d++) dockPositions.push(((d + 1) / (dockCount + 1)) * H);
    const trucks = H >= 18 && dockPositions.length >= 3
      ? [
          { minX: W + 1.46 - 0.36, maxX: W + 1.46 + 0.36, minZ: dockPositions[2] + 2.85 - 0.32, maxZ: dockPositions[2] + 2.85 + 0.32 },
          { minX: W + 1.46 - 0.36, maxX: W + 1.46 + 0.36, minZ: Math.max(0.85, dockPositions[0] - 4.55) - 0.32, maxZ: Math.max(0.85, dockPositions[0] - 4.55) + 0.32 }
        ]
      : [
          { minX: W + 1.46 - 0.36, maxX: W + 1.46 + 0.36, minZ: 0.88 - 0.32, maxZ: 0.88 + 0.32 },
          { minX: W + 1.44 - 0.36, maxX: W + 1.44 + 0.36, minZ: H - 0.82 - 0.32, maxZ: H - 0.82 + 0.32 }
        ];
    for (const ht of trucks) {
      for (const agv of f.agvs) {
        const wps = agv.waypoints || [];
        for (let i = 0; i < wps.length; i++) {
          const a = wps[i];
          const b = wps[(i + 1) % wps.length];
          const clr = boxToSegClear(ht, a.x, a.z, b.x, b.z, 0.44);
          assert.ok(clr >= 0.25, `prop_hand_truck clearance (${clr.toFixed(3)}m) must be >= 0.25m from AGV corridor`);
        }
      }
    }
  }
});

test("Round 7 delivers bilateral-denoised SSAO, inward dock daylight, frosted sky windows, weathered bollards/bumpers, clean AGV, and prop_steel_drum <= 3.05 MB", () => {
  const glbPath = path.join(ROOT, "assets", "factory_machines.glb");
  const buf = fs.readFileSync(glbPath);
  const sizeMb = buf.length / (1024 * 1024);
  assert.ok(sizeMb <= 3.05, `factory_machines.glb (${sizeMb.toFixed(2)} MB) must stay <= 3.05 MB`);

  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));
  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name));
  assert.ok(nodeNames.has("prop_steel_drum"), "factory_machines.glb must export CC0 Poly Haven prop_steel_drum");

  const matNames = new Set((gltf.materials || []).map((m) => m.name));
  for (const nm of ["mat_agv_yellow", "mat_dock_bumper_rubber", "mat_polyurethane_wheel", "mat_ph_steel_drum"]) {
    assert.ok(matNames.has(nm), `factory_machines.glb missing Round 7 material: ${nm}`);
  }

  // Dock daylight bounce must be positioned well clear of dock door slats with gentle intensity (zero circular spotlight hotspot!)
  const dockLightMatch = factory3dJs.match(/const\s+dockDaylight\s*=\s*new\s+THREE\.PointLight\(\s*0x[0-9a-fA-F]+,\s*([0-9.]+)/);
  assert.ok(dockLightMatch && parseFloat(dockLightMatch[1]) <= 6.0, `dockDaylight intensity must be <= 6.0, got ${dockLightMatch && dockLightMatch[1]}`);
  assert.ok(factory3dJs.includes("dockDaylight.position.set(W - 1.4"), "dockDaylight must sit inward at W - 1.4 well clear of dock door slats");

  // Dock frosted vision lites must avoid blown-out solid #ffffff emissive clipping
  const frostMatch = factory3dJs.match(/glass_dock_frosted[\s\S]{0,420}m\.emissiveIntensity\s*=\s*([0-9.]+)/);
  assert.ok(frostMatch && parseFloat(frostMatch[1]) <= 0.95, `glass_dock_frosted emissiveIntensity must stay <= 0.95, got ${frostMatch && frostMatch[1]}`);

  // Verify prop_steel_drum maintains >= 0.30m AGV clearance on both Starter Shop and Stage 5 Mega-Line
  function boxToSegClear(box, ax, az, bx, bz, agvHalfW) {
    const steps = Math.max(8, Math.ceil(Math.hypot(bx - ax, bz - az) / 0.15));
    let minC = Infinity;
    for (let s = 0; s <= steps; s++) {
      const t = s / steps;
      const x = ax + (bx - ax) * t;
      const z = az + (bz - az) * t;
      const dx = Math.max(box.minX - x, 0, x - box.maxX);
      const dz = Math.max(box.minZ - z, 0, z - box.maxZ);
      minC = Math.min(minC, Math.hypot(dx, dz) - agvHalfW);
    }
    return minC;
  }

  for (const f of [FSIM.createStarterFactory(2), FSIM.createMegaLineFactory()]) {
    FSIM.rebuildAgvFleet(f);
    const W = f.width;
    const H = f.height;
    const dockCount = H >= 18 ? 3 : 2;
    const dockPositions = [];
    for (let d = 0; d < dockCount; d++) dockPositions.push(((d + 1) / (dockCount + 1)) * H);
    const drums = H >= 18 && dockPositions.length >= 3
      ? [
          { x: W + 1.46, z: (dockPositions[1] + dockPositions[2]) * 0.5 + 0.34 },
          { x: W + 1.46, z: Math.max(1.55, dockPositions[0] - 3.65) }
        ]
      : [
          { x: W + 1.46, z: 1.52 },
          { x: W - 1.18, z: H + 1.05 }
        ];
    for (const dr of drums) {
      const box = { minX: dr.x - 0.30, maxX: dr.x + 0.30, minZ: dr.z - 0.30, maxZ: dr.z + 0.30 };
      for (const agv of f.agvs) {
        const wps = agv.waypoints || [];
        for (let i = 0; i < wps.length; i++) {
          const a = wps[i];
          const b = wps[(i + 1) % wps.length];
          const clr = boxToSegClear(box, a.x, a.z, b.x, b.z, 0.44);
          assert.ok(clr >= 0.30, `prop_steel_drum clearance (${clr.toFixed(3)}m) must be >= 0.30m from AGV corridor`);
        }
      }
    }
  }
});
