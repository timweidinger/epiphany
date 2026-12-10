import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

const sim = require("../sim.js");
sim.setActsUnlocked(5); // this file covers the later acts, which the live game keeps locked
const act2 = require("../act2_hustle.js");
const fsim = require("../factory_sim.js");

const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
const act2UiJs = fs.readFileSync(path.join(ROOT, "act2_ui.js"), "utf8");
const factory3dJs = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");

test("Continuous Act 1 -> Act 2 -> Act 3+ progression stays consistent across sim, act2_hustle, and factory_sim", () => {
  // 1. Act 1 Midnight Garage: assemble all 20 parts (12.0 Nm torque) -> Dyno Eureka -> Pack & Ship -> Sleep -> Phone PO
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) {
    const res = sim.installPart(s, i, 12.0);
    assert.equal(res.ok, true, "Part " + i + " should install cleanly");
    s = res.state;
  }
  assert.equal(s.installedParts.length, 20);
  assert.equal(s.phase, "dyno_ready");

  const dyno = sim.completeDynoNow(s);
  s = dyno.state;
  assert.equal(s.dyno.completed, true);
  assert.ok(s.dyno.tempC >= 82.0);

  s = sim.packAndShipPrototype(s).state;
  s = sim.sleepAndWake(s).state;
  assert.equal(s.phase, "morning_ringing");
  assert.equal(s.timeOfDay, "morning");

  s = sim.answerPhone(s).state;
  s = sim.acceptPilotPO(s).state;
  assert.equal(s.phase, "manufacturing");
  assert.equal(s.activeContract.qty, 12);

  // 2. Act 2 Home Supply Depot Crew: lowball Marek walkoff, hire 4 helpers, assign all 4 unique stations, run shift, ship
  s = act2.depotPool(s, 42).state;
  const walkoff = act2.negotiateWorker(s, "marek_p", 12);
  assert.equal(walkoff.ok, true);
  assert.equal(walkoff.outcome, "walked");
  s = walkoff.state;

  const hireIds = ["carlos_m", "devon_r", "hector_v", "toby_k"];
  for (const id of hireIds) {
    const cand = s.act2.dailyPool.find((c) => c.id === id);
    const hr = act2.negotiateWorker(s, id, cand.askRate + 4);
    assert.equal(hr.ok, true);
    assert.equal(hr.outcome, "hired");
    s = hr.state;
  }
  assert.equal(s.act2.crew.length, 4);

  const stations = ["prep_deburr", "manual_assembly", "leak_dyno_qc", "pack_ship"];
  for (let i = 0; i < 4; i++) {
    const ar = act2.assignStation(s, s.act2.crew[i].id, stations[i]);
    assert.equal(ar.ok, true);
    s = ar.state;
  }
  assert.equal(new Set(s.act2.crew.map((w) => w.stationId)).size, 4);

  const kitOrder = sim.orderKits(s, 12);
  assert.equal(kitOrder.ok, true);
  s = kitOrder.state;

  const cashBeforeShift = s.cash;
  const shift = act2.runCrewShift(s, 99);
  assert.equal(shift.ok, true);
  s = shift.state;
  assert.ok(shift.report.unitsBuilt >= 10, "Shift must build real ThermoLock-82 units");
  assert.ok(s.cash < cashBeforeShift, "Shift must deduct real payroll wages");

  const shipRes = sim.shipFinishedBatch(s);
  assert.equal(shipRes.ok, true);
  s = shipRes.state;

  const metrics = act2.buildPitchMetrics(s);
  assert.equal(metrics.unitsShipped, shipRes.shipped);
  assert.equal(metrics.cashOnHandUsd, s.cash);

  // 3. Act 2 Fundraising: Pitch Great Lakes Angels -> Term Sheet -> Wire $150,000 -> Sign Act 3 Factory Lease
  let pr = act2.startPitch(s, "great_lakes_angels");
  assert.equal(pr.ok, true);
  s = pr.state;
  const inv = act2.INVESTORS.find((x) => x.id === "great_lakes_angels");
  while (s.act2.pitchSession && s.act2.pitchSession.status === "grilling") {
    const q = inv.questions[s.act2.pitchSession.roundIndex];
    const m = act2.buildPitchMetrics(s);
    let bestIdx = 0;
    let bestScore = -999;
    q.options.forEach((opt, idx) => {
      const sc = opt.kind === "metric_proof"
        ? (Number(m[opt.metricKey] || 0) >= opt.threshold ? opt.passDelta : opt.failDelta)
        : (opt.delta || 0);
      if (sc > bestScore) {
        bestScore = sc;
        bestIdx = idx;
      }
    });
    pr = act2.answerQuestion(s, bestIdx);
    assert.equal(pr.ok, true);
    s = pr.state;
  }
  assert.equal(s.act2.pitchSession.status, "term_sheet");

  const closed = act2.closeRound(s);
  assert.equal(closed.ok, true);
  s = closed.state;
  assert.ok(s.cash >= 150000);
  assert.equal(s.act2.act3FactoryLeaseUnlocked, true);

  const lease = act2.unlockAct3FactoryLease(s);
  assert.equal(lease.ok, true);
  s = lease.state;
  assert.equal(s.act2.act3FactoryLeaseSigned, true);
  assert.equal(s.stage, 2);

  // 4. Act 3+ Factory Floor: launch Stage 2 Starter Factory with funded Seed cash, place/upgrade/demolish, Mega-Line 2,500+
  const fs = fsim.createStarterFactory(s.stage);
  assert.equal(fs.stage, 2);
  let openTile = null;
  for (let z = 1; z < fs.height - 1 && !openTile; z++) {
    for (let x = 1; x < fs.width - 1 && !openTile; x++) {
      if (!fsim.getMachineAt(fs, x, z)) openTile = { x, z };
    }
  }
  const placed = fsim.placeMachine(fs, "cnc_mill", openTile.x, openTile.z, 1, { cash: s.cash, stage: s.stage });
  assert.equal(placed.ok, true);
  s.cash = Number((s.cash + placed.cashDelta).toFixed(2));

  const demolished = fsim.demolishMachine(fs, openTile.x, openTile.z);
  assert.equal(demolished.ok, true);
  s.cash = Number((s.cash + demolished.cashDelta).toFixed(2));

  const asmCell = Object.values(fs.machines).find((m) => m.type === "assembly_cell");
  assert.ok(asmCell, "Starter Factory must contain an Assembly Cell");
  const prevTier = asmCell.tier;
  const upg = fsim.upgradeMachine(fs, asmCell.id, { cash: s.cash, stage: s.stage });
  assert.equal(upg.ok, true);
  assert.equal(asmCell.tier, prevTier + 1);

  const mega = fsim.createMegaLineFactory();
  let totalShippedDelta = 0;
  let totalRevDelta = 0;
  for (let i = 0; i < 120; i++) {
    const step = fsim.stepFactory(mega, 0.016, s);
    totalShippedDelta += step.shippedDelta;
    totalRevDelta += step.revenueDelta;
  }
  const tel = fsim.getTelemetry(mega);
  assert.ok(tel.activeParts >= 2500, "Mega-Line must sustain 2,500+ active parts");
  assert.ok(totalShippedDelta > 0 && totalRevDelta > 0, "Mega-Line must ship units and generate live revenue");
});

test("Renderer, PMREM, Crew 3D disposal, and Modal Exclusivity seams are properly guarded", () => {
  // 1. game.html disposes PMREMGenerator & temp envScene meshes right after building env maps
  assert.match(gameHtml, /pmremGen\.dispose\(\)/, "game.html must dispose pmremGen to prevent first-visit leak");
  assert.match(gameHtml, /tmpGeos\[i\]\.dispose\(\)/, "game.html must dispose temporary envScene PlaneGeometries");

  // 2. game.html PO accept does not auto-cover Act 2 Pilot Banner with factoryModal, and enterFactoryFloor closes Act 2 modal
  const acceptIdx = gameHtml.indexOf('getElementById("btnAcceptPO")');
  const acceptBlock = gameHtml.slice(acceptIdx, acceptIdx + 850);
  assert.equal(acceptBlock.includes('toggleFactoryConsole(true'), false, "PO accept must not cover Act 2 banner with factoryModal");
  const enterIdx = gameHtml.indexOf("function enterFactoryFloor()");
  const enterBlock = gameHtml.slice(enterIdx, enterIdx + 600);
  assert.ok(enterBlock.includes("EPIPHANY_ACT2_UI.close()"), "enterFactoryFloor must close Act 2 modal");
  assert.ok(enterBlock.includes("act2PilotBanner"), "enterFactoryFloor must hide Act 2 Pilot Banner");

  // 3. factory_3d.js saves and restores renderer toneMapping, outputColorSpace, and shadowMap.autoUpdate across mount/unmount
  assert.ok(factory3dJs.includes("prevToneMapping = renderer.toneMapping"), "factory_3d.js must save host toneMapping on mount");
  assert.ok(factory3dJs.includes("prevOutputColorSpace = renderer.outputColorSpace"), "factory_3d.js must save host outputColorSpace on mount");
  assert.ok(factory3dJs.includes("renderer.toneMapping = THREE.ACESFilmicToneMapping"), "factory_3d.js must enable ACESFilmicToneMapping");
  assert.ok(factory3dJs.includes("renderer.outputColorSpace = THREE.SRGBColorSpace"), "factory_3d.js must enable SRGBColorSpace");
  assert.ok(factory3dJs.includes("renderer.toneMapping = prevToneMapping"), "factory_3d.js must restore host toneMapping on unmount");
  assert.ok(factory3dJs.includes("renderer.outputColorSpace = prevOutputColorSpace"), "factory_3d.js must restore host outputColorSpace on unmount");

  // 4. act2_ui.js disposes crew3DGroup geometries/materials on rebuild and places all 4 folding tables without overlap
  assert.ok(act2UiJs.includes("disposeGroup3D(crew3DGroup)"), "act2_ui.js must dispose previous crew3DGroup before rebuild");
  const coordsMatch = act2UiJs.match(/const STATION_COORDS = (\{[\s\S]*?\});/);
  assert.ok(coordsMatch, "STATION_COORDS must be defined in act2_ui.js");
  const stationCoords = Function("return " + coordsMatch[1])();
  const keys = Object.keys(stationCoords);
  assert.equal(keys.length, 4);
  for (let i = 0; i < keys.length; i++) {
    for (let j = i + 1; j < keys.length; j++) {
      const a = stationCoords[keys[i]];
      const b = stationCoords[keys[j]];
      const dist = Math.hypot(a.x - b.x, a.z - b.z);
      assert.ok(dist >= 1.35, `Stations ${keys[i]} and ${keys[j]} are too close (${dist.toFixed(2)}m)`);
    }
  }
});

test("Audio wiring, zero-leak AudioNode cleanup, zero menu narration, and UI polish rules hold", () => {
  // AudioMgr disconnects finished nodes and exposes telemetry
  assert.ok(gameHtml.includes("src.onended = cleanup"), "AudioMgr must disconnect finished BufferSourceNodes");
  assert.ok(gameHtml.includes("osc.onended = cleanup"), "AudioMgr must disconnect finished OscillatorNodes");
  assert.ok(gameHtml.includes("getAudioStats"), "AudioMgr telemetry must be exposed for E2E verification");

  // ZERO playVoice calls inside Act 2 UI or Factory Floor 3D
  assert.equal(act2UiJs.includes("playVoice"), false, "Act 2 UI must not play narration");
  assert.equal(factory3dJs.includes("playVoice"), false, "Factory Floor 3D must not play narration");

  // Factory Floor wires Blueprint toggle tick, placement, demolish, upgrade, and mute toggle
  assert.ok(factory3dJs.includes('playSfx("sfx_ui_click")'), "Factory Floor Blueprint toggle must trigger sfx_ui_click");
  assert.ok(factory3dJs.includes('playSfx("sfx_metal_fit")'), "Factory Floor placement must trigger sfx_metal_fit");
  assert.ok(factory3dJs.includes('playSfx("sfx_ratchet")'), "Factory Floor demolish must trigger sfx_ratchet");
  assert.ok(factory3dJs.includes('playSfx("sfx_order_chime")'), "Factory Floor robotics upgrade must trigger sfx_order_chime");
  assert.ok(factory3dJs.includes('id="fBtnMute"'), "Factory Floor HUD must expose SFX On/Off mute toggle");

  // Act 2 wires walkoff, hire accept, shift run, and term sheet wire chimes
  assert.ok(act2UiJs.includes('"sfx_phone_hangup"'), "Act 2 walkoff must trigger distinct SFX");
  assert.ok(act2UiJs.includes('"sfx_order_chime"'), "Act 2 hire/shift must trigger chime SFX");
  assert.ok(act2UiJs.includes('"sfx_eureka"'), "Act 2 Seed wire/lease must trigger eureka chime");

  // Standing rules: zero em dashes, zero border-left stripes, custom dark-steel & warm-amber scrollbars
  const allSources = [
    ["game.html", gameHtml],
    ["act2_ui.js", act2UiJs],
    ["factory_3d.js", factory3dJs]
  ];
  for (const [name, src] of allSources) {
    assert.equal(src.includes("\u2014"), false, name + " must contain ZERO em dashes");
    assert.equal(/border-left\s*:/i.test(src), false, name + " must contain ZERO border-left stripes");
    assert.ok(src.includes("scrollbar-color"), name + " must style custom scrollbars");
  }
});
