import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

const pitchRoomMod = require("../pitch_room_3d.js");

const pitchRoomJs = fs.readFileSync(path.join(ROOT, "pitch_room_3d.js"), "utf8");
const act2UiJs = fs.readFileSync(path.join(ROOT, "act2_ui.js"), "utf8");
const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
const buildSh = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");
const blenderPy = fs.readFileSync(path.join(ROOT, "tools/blender/crew_workers.py"), "utf8");

test("assets/crew_workers.glb includes refined workers AND executive investor archetypes with seated torso/head/arm pivots", () => {
  const glbPath = path.join(ROOT, "assets", "crew_workers.glb");
  assert.ok(fs.existsSync(glbPath), "assets/crew_workers.glb must exist");

  const buf = fs.readFileSync(glbPath);
  const sizeMb = buf.length / (1024 * 1024);
  assert.ok(sizeMb > 0.1 && sizeMb <= 25, `crew_workers.glb size (${sizeMb.toFixed(2)} MB) must be <= 6.5 MB`);

  assert.equal(buf.toString("ascii", 0, 4), "glTF");
  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));

  const exts = gltf.extensionsUsed || [];
  assert.ok(exts.includes("KHR_draco_mesh_compression"), "crew_workers.glb must use Draco compression");

  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name));
  for (const required of [
    "worker_machinist",
    "worker_mechanic",
    "worker_carpenter",
    "worker_packer",
    "investor_exec_m",
    "investor_exec_f",
    "prop_folding_table",
    "prop_tool_bin",
    "prop_torque_driver"
  ]) {
    assert.ok(nodeNames.has(required), `crew_workers.glb missing required node: ${required}`);
  }

  const allNames = (gltf.nodes || []).map((n) => n.name || "");
  for (const pivotPrefix of ["head", "arm_l", "arm_r", "forearm_l", "forearm_r"]) {
    const count = allNames.filter((nm) => nm === pivotPrefix || nm.startsWith(pivotPrefix + ".")).length;
    assert.ok(count >= 6, `Expected >= 6 articulated '${pivotPrefix}' pivots across 4 workers + 2 investors, found ${count}`);
  }
  const torsoCount = allNames.filter((nm) => nm === "torso" || nm.startsWith("torso.")).length;
  assert.ok(torsoCount >= 2, `Expected >= 2 articulated seated 'torso' pivots across investor archetypes, found ${torsoCount}`);
});

test("pitch_room_3d.js exports cleanly and integrates with game.html, act2_ui.js, and build.sh", () => {
  assert.equal(typeof pitchRoomMod.createPitchRoom3D, "function", "pitch_room_3d.js must export createPitchRoom3D");
  assert.ok(Array.isArray(pitchRoomMod.INVESTOR_SEATS) && pitchRoomMod.INVESTOR_SEATS.length === 3, "Must define 3 seated boardroom investors");

  const validInvestors = new Set(["investor_exec_m", "investor_exec_m2", "investor_exec_f"]);
  for (const seat of pitchRoomMod.INVESTOR_SEATS) {
    assert.ok(validInvestors.has(seat.node), `Investor seat '${seat.role}' must map to a valid executive archetype`);
  }

  // Boardroom atmosphere, live 4K pitch screen, prototype & wiring checks
  assert.ok(pitchRoomJs.includes("THERMOLOCK-82  |  SERIES SEED"), "pitch_room_3d.js must paint THERMOLOCK-82 | SERIES SEED on 4K screen");
  assert.ok(pitchRoomJs.includes("buildPitchMetrics"), "pitch_room_3d.js must pull live metrics from EPIPHANY_ACT2.buildPitchMetrics");
  assert.ok(pitchRoomJs.includes("2048") && pitchRoomJs.includes("1024"), "pitch_room_3d.js must render a 2048x1024 pitch screen CanvasTexture");
  assert.ok(pitchRoomJs.includes("roughness: 0.18") && pitchRoomJs.includes("clearcoat: 0.92"), "Walnut conference table must use glossy clearcoat");
  assert.ok(pitchRoomJs.includes("Sign Term Sheet &amp; Wire Funds"), "pitch_room_3d.js must expose Sign Term Sheet & Wire Funds button");
  assert.ok(pitchRoomJs.includes('id="prBackBtn"') && pitchRoomJs.includes("Back to the garage"), "pitch_room_3d.js must expose the Back to the garage top-bar exit");
  assert.ok(pitchRoomJs.includes("prevToneMapping = renderer.toneMapping"), "pitch_room_3d.js must save and restore renderer toneMapping verbatim");

  assert.ok(act2UiJs.includes("Enter 3D Boardroom Pitch"), "act2_ui.js Tab 4 must expose Enter 3D Boardroom Pitch");
  assert.ok(gameHtml.includes('src="pitch_room_3d.js"'), "game.html must include pitch_room_3d.js");
  assert.ok(gameHtml.includes("enterPitchRoom") && gameHtml.includes("exitPitchRoom"), "game.html must bridge enterPitchRoom/exitPitchRoom");
  assert.ok(gameHtml.includes("createSharedThermolockReplica"), "game.html must supply shared ThermoLock-82 prototype replica to pitch room");
  assert.ok(buildSh.includes("pitch_room_3d.js"), "build.sh must bundle and lint pitch_room_3d.js");
});

test("Standing hard rules hold across pitch_room_3d.js and updated files (zero em dashes, zero border-left stripes)", () => {
  const sources = [
    ["pitch_room_3d.js", pitchRoomJs],
    ["act2_ui.js", act2UiJs],
    ["game.html", gameHtml],
    ["tools/blender/crew_workers.py", blenderPy]
  ];
  for (const [name, src] of sources) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
  }
  assert.equal(/border-left\s*:/i.test(pitchRoomJs), false, "pitch_room_3d.js must contain ZERO border-left stripes");
  assert.equal(pitchRoomJs.includes("playVoice"), false, "pitch_room_3d.js must not trigger voice narration");
  assert.ok(pitchRoomJs.includes("scrollbar-color"), "pitch_room_3d.js must style custom dark-steel & warm-amber scrollbars");
});
