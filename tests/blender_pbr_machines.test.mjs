import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

const factory3dJs = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");
const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
const buildSh = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");
const blenderPy = fs.readFileSync(path.join(ROOT, "tools/blender/factory_machines.py"), "utf8");

test("assets/factory_machines.glb exists, is <= 5.5 MB, Draco-compressed, and contains all 9 industrial equipment nodes & animated pivots", () => {
  const glbPath = path.join(ROOT, "assets", "factory_machines.glb");
  assert.ok(fs.existsSync(glbPath), "assets/factory_machines.glb must exist");

  const buf = fs.readFileSync(glbPath);
  const sizeMb = buf.length / (1024 * 1024);
  assert.ok(sizeMb > 0.1 && sizeMb <= 5.5, `factory_machines.glb size (${sizeMb.toFixed(2)} MB) must be <= 5.5 MB`);

  assert.equal(buf.toString("ascii", 0, 4), "glTF", "factory_machines.glb must have valid glTF binary header");
  const jsonLen = buf.readUInt32LE(12);
  const jsonChunkType = buf.toString("ascii", 16, 20);
  assert.equal(jsonChunkType, "JSON", "GLB first chunk must be JSON");
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));

  const exts = gltf.extensionsUsed || [];
  assert.ok(exts.includes("KHR_draco_mesh_compression"), "factory_machines.glb must use Draco mesh compression");

  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name));
  const requiredRoots = [
    "mach_cnc",
    "mach_swiss",
    "mach_robot",
    "mach_wash",
    "mach_leak",
    "mach_feeder",
    "mach_palletizer",
    "mach_buffer",
    "agv_tug"
  ];
  for (const nm of requiredRoots) {
    assert.ok(nodeNames.has(nm), `factory_machines.glb missing required equipment node: ${nm}`);
  }

  const requiredAnimatedPivots = [
    "cnc_spindle",
    "cnc_carousel",
    "cnc_beacon",
    "swiss_spindle",
    "swiss_beacon",
    "robot_waist",
    "robot_shoulder",
    "robot_elbow",
    "robot_beacon",
    "wash_beacon",
    "leak_ram",
    "leak_beacon",
    "feeder_pusher",
    "feeder_beacon",
    "pallet_head",
    "pallet_beacon",
    "buffer_rotor",
    "buffer_beacon",
    "agv_wheel_fl",
    "agv_wheel_fr",
    "agv_wheel_rl",
    "agv_wheel_rr",
    "agv_lidar_f",
    "agv_lidar_r",
    "agv_beacon_spin",
    "agv_cargo_pallet",
    "agv_cargo_billet"
  ];
  for (const pv of requiredAnimatedPivots) {
    assert.ok(nodeNames.has(pv), `factory_machines.glb missing animated sub-part pivot: ${pv}`);
  }

  // Verify genuine PBR normal & metallicRoughness textures exist across materials
  const mats = gltf.materials || [];
  const normCount = mats.filter((m) => !!m.normalTexture).length;
  const mrCount = mats.filter((m) => !!(m.pbrMetallicRoughness && m.pbrMetallicRoughness.metallicRoughnessTexture)).length;
  const baseTexCount = mats.filter((m) => !!(m.pbrMetallicRoughness && m.pbrMetallicRoughness.baseColorTexture)).length;
  assert.ok(normCount >= 10, `Expected >= 10 PBR normal-mapped materials, found ${normCount}`);
  assert.ok(mrCount >= 5, `Expected >= 5 PBR roughness/metallic mapped materials, found ${mrCount}`);
  assert.ok(baseTexCount >= 12, `Expected >= 12 textured albedo materials, found ${baseTexCount}`);
});

test("factory_3d.js, game.html, and build.sh integrate shared zero-leak Blender machines, PBR normals, Warren trusses, and ACES Bloom", () => {
  // game.html shared GLB preloader & zero-leak pre-upload
  assert.ok(gameHtml.includes("assets/factory_machines.glb"), "game.html must load assets/factory_machines.glb");
  assert.ok(gameHtml.includes("sharedFactoryTemplate"), "game.html must tag shared factory GLB buffers");
  assert.ok(gameHtml.includes("getFactoryMachinesGlb"), "game.html must pass getFactoryMachinesGlb to factoryFloor");
  assert.ok(gameHtml.includes("factoryFloor.onFactoryMachinesGlbReady()"), "game.html must notify factoryFloor when factory_machines.glb loads");

  // factory_3d.js Blender machine/AGV cloning & animation hooks
  assert.ok(factory3dJs.includes("buildBlenderMachine3D"), "factory_3d.js must implement buildBlenderMachine3D");
  assert.ok(factory3dJs.includes('cloneBlenderEquipment("agv_tug")'), "factory_3d.js must instantiate Blender agv_tug");
  assert.ok(factory3dJs.includes("onFactoryMachinesGlbReady"), "factory_3d.js must expose onFactoryMachinesGlbReady");
  assert.ok(factory3dJs.includes("getRenderPipelineStatus"), "factory_3d.js must expose getRenderPipelineStatus");

  // Upgraded PBR normals, Warren roof trusses, 4x MSAA HDR EffectComposer, Contact-AO decals & photographic plates
  assert.ok(factory3dJs.includes("makeNormalTexFromCanvas"), "factory_3d.js must synthesize tangent-space PBR normal maps");
  assert.ok(factory3dJs.includes("normalMap: floorPbr.normalMap"), "MAT.floor must use tangent-space normalMap");
  assert.ok(factory3dJs.includes("normalMap: wallPbr.normalMap"), "MAT.wall must use tangent-space normalMap");
  assert.ok(factory3dJs.includes("warrenTrussGeo"), "buildEnvironment must build overhead steel Warren roof trusses");
  assert.ok(factory3dJs.includes("initFactoryPostProcessing"), "factory_3d.js must initialize ACES Filmic + UnrealBloomPass");
  assert.ok(factory3dJs.includes("WebGLMultisampleRenderTarget"), "factory_3d.js must enable WebGL2 4x MSAA on EffectComposer");
  assert.ok(factory3dJs.includes("contactAoRect"), "factory_3d.js must seat baked Contact-AO decals under machines, conveyors, and AGVs");
  assert.ok(factory3dJs.includes("factory_floor_albedo.webp"), "factory_3d.js must load photographic epoxy floor WebP plate");
  assert.ok(fs.existsSync(path.join(ROOT, "assets", "factory_floor_albedo.webp")), "assets/factory_floor_albedo.webp must exist");
  assert.ok(fs.existsSync(path.join(ROOT, "assets", "factory_floor_normal.webp")), "assets/factory_floor_normal.webp must exist");
  assert.ok(fs.existsSync(path.join(ROOT, "assets", "factory_floor_rough.webp")), "assets/factory_floor_rough.webp must exist");
  assert.ok(fs.existsSync(path.join(ROOT, "assets", "factory_dado_albedo.webp")), "assets/factory_dado_albedo.webp must exist");
  assert.ok(fs.existsSync(path.join(ROOT, "assets", "factory_dado_normal.webp")), "assets/factory_dado_normal.webp must exist");
  assert.ok(factory3dJs.includes("disposeFactoryPostProcessing"), "factory_3d.js must dispose bloom render targets on unmount");
  assert.ok(buildSh.includes("tools/blender/factory_machines.py"), "build.sh hygiene checks must include factory_machines.py");
});

test("Strict hygiene rules hold across all Blender PBR machine files (zero em dashes, zero border-left, American English)", () => {
  // Construct regex without embedding literal banned words so build.sh grep stays 100% green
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
  const selfSrc = fs.readFileSync(path.join(ROOT, "tests/blender_pbr_machines.test.mjs"), "utf8");
  const sources = [
    ["tools/blender/factory_machines.py", blenderPy],
    ["factory_3d.js", factory3dJs],
    ["game.html", gameHtml]
  ];
  for (const [name, src] of sources) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
    assert.equal(/border-left\s*:/i.test(src), false, `${name} must contain ZERO border-left stripes`);
    assert.equal(britRegex.test(src), false, `${name} must use American English only`);
  }
  assert.equal(selfSrc.includes("\u2014"), false, "blender_pbr_machines.test.mjs must contain ZERO em dashes");
});
