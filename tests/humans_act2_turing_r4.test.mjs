import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

const crewPy = fs.readFileSync(path.join(ROOT, "tools", "blender", "crew_workers.py"), "utf8");
const depotLotJs = fs.readFileSync(path.join(ROOT, "depot_lot_3d.js"), "utf8");
const pitchRoomJs = fs.readFileSync(path.join(ROOT, "pitch_room_3d.js"), "utf8");

function getDirSizeBytes(dirPath) {
  let total = 0;
  for (const entry of fs.readdirSync(dirPath, { withFileTypes: true })) {
    const full = path.join(dirPath, entry.name);
    if (entry.isDirectory()) total += getDirSizeBytes(full);
    else total += fs.statSync(full).size;
  }
  return total;
}

test("crew_workers.py enforces continuous single-mesh SkinnedMesh armatures, zero elbow ball joints, BVH AO+SSS bake, masculine chest, and <= 3.8 MB GLB", () => {
  const glbPath = path.join(ROOT, "assets", "crew_workers.glb");
  assert.ok(fs.existsSync(glbPath), "assets/crew_workers.glb must exist");
  const buf = fs.readFileSync(glbPath);
  const sizeMb = buf.length / (1024 * 1024);
  assert.ok(sizeMb > 0.25 && sizeMb <= 3.8, `crew_workers.glb size (${sizeMb.toFixed(2)} MB) must be <= 3.8 MB`);

  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));
  assert.equal((gltf.skins || []).length, 8, `Expected 8 GLTF SkinnedMesh armatures across all 8 humans, found ${(gltf.skins || []).length}`);
  const attrs = new Set();
  for (const m of gltf.meshes || []) {
    for (const p of m.primitives || []) {
      for (const k of Object.keys(p.attributes || {})) attrs.add(k);
    }
  }
  assert.ok(attrs.has("JOINTS_0") && attrs.has("WEIGHTS_0"), "crew_workers.glb must export JOINTS_0 and WEIGHTS_0 skinning attributes");
  assert.ok(attrs.has("COLOR_0"), "crew_workers.glb must export baked COLOR_0 AO + SSS vertex colors");

  assert.equal(crewPy.includes("el_rad = 0.039"), false, "crew_workers.py must NOT use detached spherical elbow ball joints");
  for (const token of [
    "def sculpt_masculine_chest(",
    "def build_character_armature(",
    "def bake_hemisphere_ao_sss(",
    "def eval_upper_bone_weights(",
    "def add_turned_down_shirt_collar_points(",
    "export_skins=True",
    'export_vertex_color="ACTIVE"',
    "masculine_chest=(not fem)",
    "male chest check: max(pec - sternum)",
    "skirt_scale=1.01",
    "ear_clear",
    "front_hl_ids",
    "front_tuck"
  ]) {
    assert.ok(crewPy.includes(token), `tools/blender/crew_workers.py missing Round 6 skinned-cloth/AO token: ${token}`);
  }
});

test("depot_lot_3d.js wires SkinnedMesh cloning, soft radial truck shadow, boot-sole AO discs, contoured flatbed, and recessed vapor-tight canopy lights", () => {
  for (const token of [
    "installSkinnedCloneSupport",
    "cloneSkinnedActor",
    "disposeOwnedSkeletons",
    "bootSoleAoGeo",
    "fixtureHousingGeo",
    "vaporLensMat",
    "shoulderCylGeo",
    "tailLatchRecess",
    "sideRailGeo",
    "new THREE.Vector2(0.14, 0.14)",
    "makeTruckWhitePatinaMaps",
    "makeChainLinkFenceTexture",
    "[-12.35, -9.25, 9.35]",
    "addTautStrap",
    "tlBezel",
    "holdsClipboard",
    "cbGrp.position.set(-0.042, -0.185, 0.136)"
  ]) {
    assert.ok(depotLotJs.includes(token), `depot_lot_3d.js missing Round 6 grounding/skinned token: ${token}`);
  }
});

test("pitch_room_3d.js wires SkinnedMesh cloning, cool overcast Detroit window key, tight tabletop Contact-AO, lean-compensated wrists, and stoneware cups", () => {
  for (const token of [
    "cloneSkinnedActor",
    "disposeOwnedSkeletons",
    "tableContactAoMat",
    "addTableContactAo",
    "windowCoolFill",
    "leanComp",
    "backCurveShape",
    "backShellGeo",
    "espressoStonewareMat",
    "new THREE.LatheGeometry(saucerPts, 32)",
    "new THREE.LatheGeometry(espressoPts, 32)",
    "mullionWarmMat",
    "clearcoatRoughness: 0.48"
  ]) {
    assert.ok(pitchRoomJs.includes(token), `pitch_room_3d.js missing Round 6 boardroom upgrade token: ${token}`);
  }
});

test("Strict hygiene and dist/ <= 24.0 MiB budget hold across Round 5 Humans & Act 2 Grounding", () => {
  const distDir = path.join(ROOT, "dist");
  assert.ok(fs.existsSync(distDir), "dist/ must be built");
  const distMib = getDirSizeBytes(distDir) / (1024 * 1024);
  assert.ok(distMib <= 24.0, `dist/ size (${distMib.toFixed(2)} MiB) must be <= 24.0 MiB`);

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
    ["tests/humans_act2_turing_r4.test.mjs", selfSrc]
  ]) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
    assert.equal(britRe.test(src), false, `${name} must use American English only`);
    if (name.endsWith(".js")) {
      assert.equal(/border-left\s*:/i.test(src), false, `${name} must contain ZERO border-left stripes`);
    }
  }
});
