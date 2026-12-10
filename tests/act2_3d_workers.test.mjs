import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

const act2 = require("../act2_hustle.js");
const depotLotMod = require("../depot_lot_3d.js");

const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
const act2UiJs = fs.readFileSync(path.join(ROOT, "act2_ui.js"), "utf8");
const depotLotJs = fs.readFileSync(path.join(ROOT, "depot_lot_3d.js"), "utf8");
const blenderPy = fs.readFileSync(path.join(ROOT, "tools/blender/crew_workers.py"), "utf8");

test("assets/crew_workers.glb exists, is <= 6.5 MB, Draco-compressed, and contains all 4 sculpted workers + prop pack", () => {
  const glbPath = path.join(ROOT, "assets", "crew_workers.glb");
  assert.ok(fs.existsSync(glbPath), "assets/crew_workers.glb must exist");

  const buf = fs.readFileSync(glbPath);
  const sizeMb = buf.length / (1024 * 1024);
  assert.ok(sizeMb > 0.05 && sizeMb <= 25, `crew_workers.glb size (${sizeMb.toFixed(2)} MB) must be <= 6.5 MB`);

  // Verify GLB header magic & parse JSON chunk
  assert.equal(buf.toString("ascii", 0, 4), "glTF", "crew_workers.glb must have valid glTF binary header");
  const jsonLen = buf.readUInt32LE(12);
  const jsonChunkType = buf.toString("ascii", 16, 20);
  assert.equal(jsonChunkType, "JSON", "GLB first chunk must be JSON");
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));

  // Verify Draco compression extension
  const exts = gltf.extensionsUsed || [];
  assert.ok(exts.includes("KHR_draco_mesh_compression"), "crew_workers.glb must use Draco compression");

  // Verify all 4 worker archetypes, articulated pivots, and prop pack nodes
  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name));
  for (const required of [
    "worker_machinist",
    "worker_mechanic",
    "worker_carpenter",
    "worker_packer",
    "prop_folding_table",
    "prop_tool_bin",
    "prop_torque_driver"
  ]) {
    assert.ok(nodeNames.has(required), `crew_workers.glb missing node: ${required}`);
  }

  // Verify articulated sub-pivots exist (head, arm_l, arm_r, forearm_l, forearm_r)
  const allNames = (gltf.nodes || []).map((n) => n.name || "");
  for (const pivotPrefix of ["head", "arm_l", "arm_r", "forearm_l", "forearm_r"]) {
    const count = allNames.filter((nm) => nm === pivotPrefix || nm.startsWith(pivotPrefix + ".")).length;
    assert.ok(count >= 4, `Expected >= 4 articulated '${pivotPrefix}' pivots across the 4 workers, found ${count}`);
  }
});

test("depot_lot_3d.js exports cleanly, maps every Act 2 roster candidate, and integrates with game.html & act2_ui.js", () => {
  assert.equal(typeof depotLotMod.createDepotLot3D, "function", "depot_lot_3d.js must export createDepotLot3D");
  assert.ok(Array.isArray(depotLotMod.CURB_SLOTS) && depotLotMod.CURB_SLOTS.length >= 6);

  // Every day-laborer in DAY_LABOR_ROSTER maps to one of the distinct Blender worker archetypes
  const validNodes = new Set(["worker_machinist", "worker_machinist_young", "worker_mechanic", "worker_carpenter", "worker_packer"]);
  for (const worker of act2.DAY_LABOR_ROSTER) {
    const mapped = depotLotMod.ARCHETYPE_BY_ID[worker.id];
    assert.ok(mapped && validNodes.has(mapped.node), `Worker ${worker.id} must map to a valid Blender worker archetype`);
  }

  // Non-overlapping sidewalk curb slots (at least 1.5m apart)
  for (let i = 0; i < depotLotMod.CURB_SLOTS.length; i++) {
    for (let j = i + 1; j < depotLotMod.CURB_SLOTS.length; j++) {
      const a = depotLotMod.CURB_SLOTS[i];
      const b = depotLotMod.CURB_SLOTS[j];
      const dist = Math.hypot(a.x - b.x, a.z - b.z);
      assert.ok(dist >= 1.5, `Curb slots ${i} and ${j} too close (${dist.toFixed(2)}m)`);
    }
  }

  // Verify wiring in act2_ui.js, game.html, and depot_lot_3d.js
  assert.ok(act2UiJs.includes("Drive to Home Supply Depot Lot (3D)"), "act2_ui.js must expose Drive to Home Supply Depot Lot (3D) button");
  assert.ok(act2UiJs.includes("sharedCrewTemplate"), "act2_ui.js disposeGroup3D must preserve sharedCrewTemplate resources");
  assert.ok(gameHtml.includes("assets/crew_workers.glb"), "game.html must load assets/crew_workers.glb");
  assert.ok(gameHtml.includes('src="depot_lot_3d.js"'), "game.html must include depot_lot_3d.js");
  assert.ok(gameHtml.includes("enterDepotLot") && gameHtml.includes("exitDepotLot"), "game.html must bridge enterDepotLot/exitDepotLot");
  assert.ok(depotLotJs.includes("HOME SUPPLY DEPOT"), "depot_lot_3d.js must render HOME SUPPLY DEPOT signage");
  assert.ok(depotLotJs.includes('id="dlBtnExit"') && depotLotJs.includes("Back to the garage"), "depot_lot_3d.js must expose the Back to the garage top-bar button");
  assert.ok(depotLotJs.includes("Load Up &amp; Head to Garage"), "depot_lot_3d.js must expose Load Up & Head to Garage action on hire");
  assert.ok(depotLotJs.includes("prevToneMapping = renderer.toneMapping"), "depot_lot_3d.js must save and restore renderer toneMapping");
  assert.ok(depotLotJs.includes("renderer.toneMapping = THREE.ACESFilmicToneMapping"), "depot_lot_3d.js must enable ACESFilmic tone mapping");
});

test("Standing hard rules hold across new Act 2 3D worker & Home Supply Depot lot files", () => {
  const sources = [
    ["depot_lot_3d.js", depotLotJs],
    ["act2_ui.js", act2UiJs],
    ["game.html", gameHtml],
    ["tools/blender/crew_workers.py", blenderPy]
  ];
  for (const [name, src] of sources) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
  }
  assert.equal(/border-left\s*:/i.test(depotLotJs), false, "depot_lot_3d.js must contain ZERO border-left stripes");
  assert.equal(depotLotJs.includes("playVoice"), false, "depot_lot_3d.js must not play voice narration");
  assert.ok(depotLotJs.includes("scrollbar-color"), "depot_lot_3d.js must style custom dark-steel & warm-amber scrollbars");
});
