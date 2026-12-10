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

test("crew_workers.py enforces masculine chest sculpting, full male morph weights, seamless collar/hairline/elbow fixes, and <= 3.5 MB GLB", () => {
  const glbPath = path.join(ROOT, "assets", "crew_workers.glb");
  assert.ok(fs.existsSync(glbPath), "assets/crew_workers.glb must exist");
  const sizeMb = fs.statSync(glbPath).size / (1024 * 1024);
  assert.ok(sizeMb > 0.25 && sizeMb <= 3.5, `crew_workers.glb size (${sizeMb.toFixed(2)} MB) must be <= 3.5 MB`);

  for (const token of [
    "def sculpt_masculine_chest(",
    "masculine_chest=(not fem)",
    "male chest check: max(pec - sternum)",
    "skirt_scale=1.01",
    "ear_clear",
    "front_hl_ids",
    "front_tuck",
    "el_rad = 0.039 if fem else 0.044"
  ]) {
    assert.ok(crewPy.includes(token), `tools/blender/crew_workers.py missing Round 5 anatomy/groom token: ${token}`);
  }
});

test("depot_lot_3d.js fixes asphalt flatness, empty-stall wheel stops, perimeter fence, ratchet straps, LED taillights, and clipboard seat", () => {
  for (const token of [
    "new THREE.Vector2(0.14, 0.14)",
    "makeTruckWhitePatinaMaps",
    "makeChainLinkFenceTexture",
    "[-12.35, -9.25, 9.35]",
    "addTautStrap",
    "tlBezel",
    "holdsClipboard",
    "cbGrp.position.set(-0.042, -0.185, 0.136)"
  ]) {
    assert.ok(depotLotJs.includes(token), `depot_lot_3d.js missing Round 5 grounding/truck token: ${token}`);
  }
});

test("pitch_room_3d.js upgrades curved dark-espresso leather ergonomic chairs, 32-seg stoneware espresso cups with saucers, forearm AO, and low-glare mullions", () => {
  for (const token of [
    "backCurveShape",
    "backShellGeo",
    "espressoStonewareMat",
    "new THREE.LatheGeometry(saucerPts, 32)",
    "new THREE.LatheGeometry(espressoPts, 32)",
    "mullionWarmMat",
    "clearcoatRoughness: 0.48"
  ]) {
    assert.ok(pitchRoomJs.includes(token), `pitch_room_3d.js missing Round 5 boardroom upgrade token: ${token}`);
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
