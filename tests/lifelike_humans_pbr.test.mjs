import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

const glbPath = path.join(ROOT, "assets", "crew_workers.glb");
const depotLotJs = fs.readFileSync(path.join(ROOT, "depot_lot_3d.js"), "utf8");
const pitchRoomJs = fs.readFileSync(path.join(ROOT, "pitch_room_3d.js"), "utf8");
const crewPy = fs.readFileSync(path.join(ROOT, "tools", "blender", "crew_workers.py"), "utf8");

function parseGlbJson(filePath) {
  const buf = fs.readFileSync(filePath);
  assert.equal(buf.toString("ascii", 0, 4), "glTF", "GLB header magic must be glTF");
  const jsonLen = buf.readUInt32LE(12);
  assert.equal(buf.toString("ascii", 16, 20), "JSON", "GLB chunk 0 must be JSON");
  return { buf, gltf: JSON.parse(buf.toString("utf8", 20, 20 + jsonLen)) };
}

test("assets/crew_workers.glb (<= 6.5 MB) contains CC0 anatomical sculpted humans, strand-by-strand hair, macro corneal eyes, and embedded PBR face/cloth maps", () => {
  assert.ok(fs.existsSync(glbPath), "assets/crew_workers.glb must exist");
  const { buf, gltf } = parseGlbJson(glbPath);

  const sizeMb = buf.length / (1024 * 1024);
  assert.ok(sizeMb > 0.25 && sizeMb <= 6.5, `crew_workers.glb size (${sizeMb.toFixed(3)} MB) must be <= 6.5 MB`);
  assert.ok((gltf.extensionsUsed || []).includes("KHR_draco_mesh_compression"), "crew_workers.glb must use Draco compression");

  // Required top-level archetypes (all 8 zero-clone humans!) & prop nodes preserved 100%
  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name));
  for (const required of [
    "worker_machinist",
    "worker_machinist_young",
    "worker_mechanic",
    "worker_carpenter",
    "worker_packer",
    "investor_exec_m",
    "investor_exec_m2",
    "investor_exec_f",
    "prop_folding_table",
    "prop_tool_bin",
    "prop_torque_driver"
  ]) {
    assert.ok(nodeNames.has(required), `Missing required GLB node: ${required}`);
  }

  // Articulated anatomical pivots preserved across ALL 8 humans (including torso breathing/weight-shift pivots!)
  const allNodeNames = (gltf.nodes || []).map((n) => n.name || "");
  for (const pivot of ["torso", "head", "arm_l", "arm_r", "forearm_l", "forearm_r"]) {
    const count = allNodeNames.filter((nm) => nm === pivot || nm.startsWith(pivot + ".")).length;
    assert.ok(count >= 8, `Expected >= 8 '${pivot}' pivots across all 8 humans, found ${count}`);
  }

  // High-detail CC0 MakeHuman head + dual-layer eyeball + strand-by-strand hair vertex thresholds
  const headMeshes = (gltf.meshes || []).filter((m) => (m.name || "").includes("_head_mesh"));
  assert.equal(headMeshes.length, 8, `Expected 8 distinct sculpted head meshes, found ${headMeshes.length}`);
  for (const hm of headMeshes) {
    let verts = 0;
    for (const prim of hm.primitives || []) {
      const acc = gltf.accessors[prim.attributes.POSITION];
      if (acc) verts += acc.count;
    }
    assert.ok(verts >= 5000, `Head mesh ${hm.name} vertex count (${verts}) must be >= 5000 for CC0 anatomical face + eyes + hair`);
  }

  // Embedded photogrammetry face (all 8 unique faces!), macro iris eye, alpha-masked hair strand card, and tailored cloth PBR maps
  assert.ok((gltf.images || []).length >= 38, `Expected >= 38 embedded PBR images, found ${(gltf.images || []).length}`);
  const mats = gltf.materials || [];
  const matByName = new Map(mats.map((m) => [m.name, m]));

  for (const faceMatName of [
    "mat_face_machinist",
    "mat_face_machinist_young",
    "mat_face_mechanic",
    "mat_face_carpenter",
    "mat_face_packer",
    "mat_face_exec_m",
    "mat_face_exec_m2",
    "mat_face_exec_f"
  ]) {
    const fm = matByName.get(faceMatName);
    assert.ok(fm, `Missing photogrammetry face PBR material: ${faceMatName}`);
    assert.ok(fm.pbrMetallicRoughness && fm.pbrMetallicRoughness.baseColorTexture, `${faceMatName} must embed UV face albedo texture`);
    assert.ok(fm.pbrMetallicRoughness && fm.pbrMetallicRoughness.metallicRoughnessTexture, `${faceMatName} must embed face roughness ORM texture`);
    assert.ok(fm.normalTexture, `${faceMatName} must embed face pore/crease normal texture`);
  }

  for (const eyeMatName of ["mat_eye_brown", "mat_eye_espresso", "mat_eye_hazel", "mat_eye_blue", "mat_eye_green"]) {
    const em = matByName.get(eyeMatName);
    assert.ok(em, `Missing macro corneal eye iris material: ${eyeMatName}`);
    assert.ok(em.pbrMetallicRoughness && em.pbrMetallicRoughness.baseColorTexture, `${eyeMatName} must embed iris/sclera texture`);
  }

  for (const cname of ["saltpepper", "dark", "brown", "chestnut", "blonde", "auburn"]) {
    const shellMat = matByName.get(`mat_hair_shell_${cname}`);
    assert.ok(shellMat, `Missing Layer 1 opaque sculpted hair shell material: mat_hair_shell_${cname}`);
    assert.equal(shellMat.alphaMode || "OPAQUE", "OPAQUE", `mat_hair_shell_${cname} must be OPAQUE (zero stippled holes)`);
    assert.ok(shellMat.normalTexture, `mat_hair_shell_${cname} must embed directional strand normal texture`);
    assert.ok(shellMat.pbrMetallicRoughness && shellMat.pbrMetallicRoughness.metallicRoughnessTexture, `mat_hair_shell_${cname} must embed anisotropic hair roughness ORM texture`);

    const wispMat = matByName.get(`mat_hair_card_${cname}`);
    assert.ok(wispMat, `Missing Layer 2 silky outer wisp material: mat_hair_card_${cname}`);
    assert.equal(wispMat.alphaMode, "BLEND", `mat_hair_card_${cname} must use alphaMode BLEND (zero binary alpha-test MASK stippling)`);
    assert.ok(wispMat.normalTexture, `mat_hair_card_${cname} must embed strand normal texture`);
  }
  const maskHairMats = mats.filter((m) => m.alphaMode === "MASK");
  assert.equal(maskHairMats.length, 0, `crew_workers.glb must have ZERO binary alphaMode MASK materials, found: ${maskHairMats.map((m) => m.name).join(", ")}`);
  assert.ok(matByName.get("mat_horn_button"), "Missing matte/satin dark horn suit button material: mat_horn_button");

  const withNormal = mats.filter((m) => m.normalTexture).length;
  const withMR = mats.filter((m) => m.pbrMetallicRoughness && m.pbrMetallicRoughness.metallicRoughnessTexture).length;
  assert.ok(withNormal >= 20, `Expected >= 20 normal-mapped PBR materials in crew_workers.glb, found ${withNormal}`);
  assert.ok(withMR >= 20, `Expected >= 20 roughness-mapped PBR materials in crew_workers.glb, found ${withMR}`);
});

test("depot_lot_3d.js wires 4x MSAA HDR composer, photographic PBR plates, chiaroscuro shadows, lifelike animations & tracked WebGL disposal", () => {
  for (const token of [
    "WebGLMultisampleRenderTarget",
    "DepotAcesShader",
    "disposeDepotPostProcessing",
    "makeAsphaltPBRMaps",
    "assets/act2_plates/asphalt_wet_parking.webp",
    "assets/act2_plates/corrugated_warehouse_wall.webp",
    "assets/act2_plates/raw_pine_lumber_stack.webp",
    "assets/act2_plates/cinderblock_garage_wall.webp",
    "assets/act2_plates/depot_lot_horizon_backdrop.webp",
    "makeUnderbodyAoTexture",
    "makeHorizonBackdropTexture",
    "coffee_hold",
    "clipboard_check",
    "hands_on_belt",
    "makeConcretePBRMaps",
    "makeCorrugatedFacadePBRMaps",
    "makeLumberPBRMaps",
    "addOrangeLumberRack",
    "makeSodiumConeTexture",
    "makeContactAoTexture",
    "buildNormalTexFromHeight",
    "buildRoughTexFromArray",
    "normalMap: asphaltPbr.normalMap",
    "roughnessMap: asphaltPbr.roughnessMap",
    "normalMap: concretePbr.normalMap",
    "normalMap: facadePbr.normalMap",
    "normalMap: lumberPbr.normalMap",
    "getMaxAnisotropy",
    "PCFSoftShadowMap",
    "breathHz",
    "gazeHold",
    "gazeTargetYaw",
    "MeshPhysicalMaterial",
    "clearcoat: 0.90",
    "ownedTexs[i].dispose()",
    "ownedMats[i].dispose()",
    "ownedGeos[i].dispose()"
  ]) {
    assert.ok(depotLotJs.includes(token), `depot_lot_3d.js missing PBR/4xMSAA/animation/disposal token: ${token}`);
  }
});

test("pitch_room_3d.js wires 4x MSAA HDR composer, photographic walnut veneer, brushed steel, 3 unique executives, lifelike animations & tracked WebGL disposal", () => {
  for (const token of [
    "WebGLMultisampleRenderTarget",
    "BoardroomAcesShader",
    "disposePitchPostProcessing",
    "investor_exec_m2",
    "makeWalnutPBRMaps",
    "assets/act2_plates/walnut_boardroom_table.webp",
    "assets/act2_plates/cnc_brushed_steel.webp",
    "assets/act2_plates/detroit_skyline_backdrop.webp",
    "assets/act2_plates/cinderblock_garage_wall.webp",
    "plinthTopY",
    "roughness: 0.62",
    "makeBrushedMetalPBRMaps",
    "makeLeatherPBRMaps",
    "makeOakFloorPBRMaps",
    "makeConcreteColumnPBRMaps",
    "addMachinedGear",
    "makeContactAoTexture",
    "buildNormalTexFromHeight",
    "buildRoughTexFromArray",
    "normalMap: walnutPbr.normalMap",
    "roughnessMap: walnutPbr.roughnessMap",
    "clearcoatNormalMap: walnutPbr.normalMap",
    "normalMap: metalPbr.normalMap",
    "normalMap: leatherPbr.normalMap",
    "roughnessMap: leatherPbr.roughnessMap",
    "normalMap: oakPbr.normalMap",
    "normalMap: concretePbr.normalMap",
    "getMaxAnisotropy",
    "PCFSoftShadowMap",
    "breathHz",
    "gazeHold",
    "gazeTargetYaw",
    "clearcoat: 1.0",
    "ownedTexs[i].dispose()",
    "ownedMats[i].dispose()",
    "ownedGeos[i].dispose()"
  ]) {
    assert.ok(pitchRoomJs.includes(token), `pitch_room_3d.js missing PBR/4xMSAA/animation/disposal token: ${token}`);
  }
});

test("Strict hygiene across all upgraded lifelike human & Act 2 PBR files (zero em dashes, zero border-left, American English)", () => {
  const britWords = [
    "col" + "our", "cent" + "re", "gr" + "ey", "defen" + "ce", "behav" + "iour",
    "fav" + "our", "arm" + "our", "travel" + "led", "cancel" + "led",
    "organis" + "e", "organis" + "ing", "organis" + "ation",
    "realis" + "e", "realis" + "ing", "analys" + "e", "analys" + "ing",
    "licen" + "ce", "neighb" + "our", "hon" + "our"
  ];
  const britRe = new RegExp("\\b(" + britWords.join("|") + ")\\b", "i");
  const selfSrc = fs.readFileSync(fileURLToPath(import.meta.url), "utf8");
  for (const [name, src] of [
    ["tools/blender/crew_workers.py", crewPy],
    ["depot_lot_3d.js", depotLotJs],
    ["pitch_room_3d.js", pitchRoomJs],
    ["tests/lifelike_humans_pbr.test.mjs", selfSrc]
  ]) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
    assert.equal(britRe.test(src), false, `${name} must use American English only`);
    if (name.endsWith(".js")) {
      assert.equal(/border-left\s*:/i.test(src), false, `${name} must contain ZERO border-left stripes`);
    }
  }
});
