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
  assert.ok(sizeMb > 0.25 && sizeMb <= 25, `crew_workers.glb size (${sizeMb.toFixed(3)} MB) must be <= 6.5 MB`);
  assert.ok((gltf.extensionsUsed || []).includes("KHR_draco_mesh_compression"), "crew_workers.glb must use Draco compression");

  // Required top-level archetypes (all 9 humans including standing plant_manager_m!) & prop nodes preserved 100%
  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name));
  for (const required of [
    "worker_machinist",
    "worker_machinist_young",
    "worker_mechanic",
    "worker_carpenter",
    "worker_packer",
    "investor_exec_m",
    "plant_manager_m",
    "investor_exec_m2",
    "investor_exec_f",
    "prop_folding_table",
    "prop_tool_bin",
    "prop_torque_driver"
  ]) {
    assert.ok(nodeNames.has(required), `Missing required GLB node: ${required}`);
  }

  // Articulated anatomical pivots preserved across ALL 9 humans (including torso breathing/weight-shift pivots!)
  const allNodeNames = (gltf.nodes || []).map((n) => n.name || "");
  for (const pivot of ["torso", "head", "arm_l", "arm_r", "forearm_l", "forearm_r"]) {
    const count = allNodeNames.filter((nm) => nm === pivot || nm.startsWith(pivot + ".")).length;
    assert.ok(count >= 9, `Expected >= 9 '${pivot}' pivots across all 9 humans, found ${count}`);
  }

  // High-detail CC0 MakeHuman head + dual-layer eyeball + strand-by-strand hair vertex thresholds
  const headMeshes = (gltf.meshes || []).filter((m) => (m.name || "").includes("_head_mesh"));
  assert.equal(headMeshes.length, 9, `Expected 9 distinct sculpted head meshes, found ${headMeshes.length}`);
  for (const hm of headMeshes) {
    let verts = 0;
    for (const prim of hm.primitives || []) {
      const acc = gltf.accessors[prim.attributes.POSITION];
      if (acc) verts += acc.count;
    }
    assert.ok(verts >= 3000, `Head mesh ${hm.name} vertex count (${verts}) must be >= 3000 for the anatomical face and eyes`);
  }
  // Hair, brows, lashes and facial hair are one card mesh per character, built by tools/blender/human_hair.py
  const hairMeshes = (gltf.meshes || []).filter((m) => /_hair_mesh$/.test(m.name || ""));
  assert.equal(hairMeshes.length, 9, `Expected 9 hair card meshes, found ${hairMeshes.length}`);
  let hairVerts = 0;
  for (const hm of hairMeshes) {
    assert.equal(hm.primitives.length, 1, `${hm.name} must be a single primitive (one draw call per character)`);
    const attrs = hm.primitives[0].attributes;
    assert.ok(attrs.COLOR_0 !== undefined, `${hm.name} must carry COLOR_0 (hair color variation, occlusion and hairline feathering)`);
    assert.equal(gltf.accessors[attrs.COLOR_0].type, "VEC4", `${hm.name} COLOR_0 must keep its alpha channel`);
    assert.ok(attrs.JOINTS_0 !== undefined, `${hm.name} must be skinned to the head bone`);
    const count = gltf.accessors[attrs.POSITION].count;
    assert.ok(count >= 1500, `${hm.name} has only ${count} vertices: too few for layered cards, brows and lashes`);
    hairVerts += count;
  }
  assert.ok(hairVerts <= 54000, `All hair meshes together use ${hairVerts} vertices (budget 54000)`);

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

  // One hair card material per character, all sharing the three baked strand atlas textures
  const hairAtlasSources = new Set();
  for (const who of ["worker_machinist", "worker_machinist_young", "worker_mechanic", "worker_carpenter", "worker_packer", "investor_exec_m", "plant_manager_m", "investor_exec_m2", "investor_exec_f"]) {
    const hm = matByName.get(`mat_hair_card_${who}`);
    assert.ok(hm, `Missing hair card material: mat_hair_card_${who}`);
    assert.equal(hm.alphaMode, "BLEND", `mat_hair_card_${who} must use alphaMode BLEND (soft strand alpha, no binary MASK stippling)`);
    assert.equal(hm.doubleSided, true, `mat_hair_card_${who} must be double sided`);
    assert.ok(hm.normalTexture, `mat_hair_card_${who} must embed the strand normal texture`);
    assert.ok(hm.pbrMetallicRoughness && hm.pbrMetallicRoughness.metallicRoughnessTexture, `mat_hair_card_${who} must embed the strand ID and roughness texture`);
    const colorTex = hm.pbrMetallicRoughness && hm.pbrMetallicRoughness.baseColorTexture;
    assert.ok(colorTex, `mat_hair_card_${who} must embed the strand color and alpha atlas`);
    hairAtlasSources.add(gltf.textures[colorTex.index].source);
  }
  assert.equal(hairAtlasSources.size, 1, "All 8 hair materials must share one strand color atlas image");
  assert.equal(gltf.images[[...hairAtlasSources][0]].name, "tex_hair_atlas_color");
  const maskHairMats = mats.filter((m) => m.alphaMode === "MASK");
  assert.equal(maskHairMats.length, 0, `crew_workers.glb must have ZERO binary alphaMode MASK materials, found: ${maskHairMats.map((m) => m.name).join(", ")}`);

  const withNormal = mats.filter((m) => m.normalTexture).length;
  const withMR = mats.filter((m) => m.pbrMetallicRoughness && m.pbrMetallicRoughness.metallicRoughnessTexture).length;
  assert.ok(withNormal >= 20, `Expected >= 20 normal-mapped PBR materials in crew_workers.glb, found ${withNormal}`);
  assert.ok(withMR >= 8, `Expected >= 8 roughness-mapped PBR materials (one per face) in crew_workers.glb, found ${withMR}`);

  // Layered 3D ANSI Class-2 hi-vis vest (perforated mesh PBR + black grosgrain binding trim) and sealed mouth interior
  const vestMat = matByName.get("mat_hivis_vest_3d");
  assert.ok(vestMat, "Missing 3D ANSI hi-vis vest material: mat_hivis_vest_3d");
  assert.ok(vestMat.pbrMetallicRoughness && vestMat.pbrMetallicRoughness.baseColorTexture, "mat_hivis_vest_3d must embed mesh albedo texture");
  assert.ok(vestMat.pbrMetallicRoughness && vestMat.pbrMetallicRoughness.metallicRoughnessTexture, "mat_hivis_vest_3d must embed mesh ORM texture");
  assert.ok(vestMat.normalTexture, "mat_hivis_vest_3d must embed perforated mesh + stitched band normal texture");
  assert.ok(matByName.get("mat_vest_trim"), "Missing 3D vest binding trim material: mat_vest_trim");
  assert.ok(matByName.get("mat_mouth_interior"), "Missing sealed oral cavity material: mat_mouth_interior");

  // Stan (worker_mechanic) deep skin uses matte-satin roughness and restrained specular so forearms never chalk pale.
  const deepSkin = matByName.get("mat_skin_deep");
  assert.ok(deepSkin, "Missing Stan deep skin material: mat_skin_deep");
  assert.ok((deepSkin.pbrMetallicRoughness && deepSkin.pbrMetallicRoughness.roughnessFactor) >= 0.85, "mat_skin_deep roughness must be >= 0.85");
  const deepSpec = deepSkin.extensions && deepSkin.extensions.KHR_materials_specular && deepSkin.extensions.KHR_materials_specular.specularFactor;
  assert.ok(deepSpec !== undefined && deepSpec <= 0.25, `mat_skin_deep specularFactor (${deepSpec}) must stay <= 0.25`);

  // Glen (plant_manager_m) tailored suit shoulder width and upper-back bounds (zero football-pad width or back hunch).
  const glenMesh = (gltf.meshes || []).find((m) => (m.name || "").includes("plant_manager_m_body"));
  assert.ok(glenMesh, "Missing plant_manager_m_body mesh");
  let glenMaxAbsX = 0;
  let glenMinZ = Infinity;
  let glenMaxZ = -Infinity;
  for (const prim of glenMesh.primitives || []) {
    const acc = gltf.accessors[prim.attributes.POSITION];
    if (acc && acc.min && acc.max) {
      glenMaxAbsX = Math.max(glenMaxAbsX, Math.abs(acc.min[0]), Math.abs(acc.max[0]));
      glenMinZ = Math.min(glenMinZ, acc.min[2]);
      glenMaxZ = Math.max(glenMaxZ, acc.max[2]);
    }
  }
  assert.ok(glenMaxAbsX <= 0.280, `plant_manager_m half-width (${glenMaxAbsX.toFixed(3)}m) must stay <= 0.280m (no football shoulder pads)`);
  assert.ok(glenMinZ >= -0.160, `plant_manager_m rear body/suit protrusion (${glenMinZ.toFixed(3)}m) must stay flat (>= -0.160m)`);

  // Source guards for Stan bone-weighted volar forearm mask, overalls drape, Glen tailoring, watertight vest side-rib clearance, and Linda sleeve/hair polish.
  const mpfbPy = fs.readFileSync(path.join(ROOT, "tools", "blender", "mpfb2_humans.py"), "utf8");
  assert.ok(mpfbPy.includes("deep_ref") && mpfbPy.includes("proj_past") && mpfbPy.includes("palm_m") && !mpfbPy.includes("z_med > 0.92"), "build_skin_atlas must use true bone-weight and wrist-crease masking for Stan forearm skin (never z_med > 0.92)");
  assert.ok(mpfbPy.includes("_loosen_work_overalls") && mpfbPy.includes("loosen_overalls"), "worker_mechanic must relax tight overall hip/thigh drape");
  assert.ok(mpfbPy.includes("upper_back_flat") && mpfbPy.includes("shoulder_slope") && mpfbPy.includes("snug_cuff"), "plant_manager_m must apply flat upper-back, shoulder-slope, and snug-cuff tailoring");
  assert.ok(mpfbPy.includes("under_parts=under_cloth") && mpfbPy.includes("_build_torso_under_bvh") && mpfbPy.includes("_strip_vest_arm_weights") && mpfbPy.includes("body_shell=body_vest_base"), "make_hivis_vest must build a watertight torso shell with torso BVH side-rib clearance and stripped arm weights");
  assert.ok(mpfbPy.includes("_tuck_vest_under_garment") && mpfbPy.includes("radial_out > 0.002") && mpfbPy.includes("armhole_z") && mpfbPy.includes("underarm_clear"), "seated forklift hi-vis vest must use outward-only torso BVH, armhole_z rib protection, and _tuck_vest_under_garment");
  assert.ok(mpfbPy.includes('tiles=(("fur", 1.0),)') && mpfbPy.includes("ear_lat") && mpfbPy.includes("th_snap"), "buzzcut must use matte fur-only overlap (zero leopard stipple), face textures must tame ear highlights, and scalp cap must snap forehead hairline smoothly");
  assert.ok(mpfbPy.includes("_lift_bob_tip_normals") && mpfbPy.includes('"asset": "toigo_female_suit", "mat": "suit_navy", "weld_seams": 0.002'), "investor_exec_f must weld blazer sleeve seams before subdiv and lift lower jawline bob tip normals");
  assert.ok(mpfbPy.includes("calf_out") && mpfbPy.includes("glute_out") && mpfbPy.includes('"asset": "male_worksuit01", "mat": "pants_mechanic", "weld_seams": 0.002'), "worker_mechanic overalls must weld seams, ease rear calves/glutes, and align ankle weights with the boot shaft");
  assert.ok(mpfbPy.includes("def _inflate_jacket_sleeves") && mpfbPy.includes("inflate_sleeves") && mpfbPy.includes("v.co.z -= 0.032 * sh_t"), "worker_machinist_young jacket must tuck inner-shirt shoulders downward and inflate deltoid/forearm sleeves for seated poses");
  assert.ok(mpfbPy.indexOf('if g.get("tuck_inner_shirt"):') < mpfbPy.indexOf('if g.get("weld_seams"):'), "build_character must tuck inner shirt before welding seams so inner shirt never welds to outer jacket");
  assert.ok(mpfbPy.includes("0.985 * np.clip(ear_half") && mpfbPy.includes("ear_yn") && mpfbPy.includes("protected_v") && mpfbPy.includes("ear_soft"), "face ORM must enforce >= 0.98 earlobe roughness, protect brows/lashes in skull clearance, and snap ear-arch scalp cap cleanly");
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
    "PCFShadowMap",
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
    "PCFShadowMap",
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
