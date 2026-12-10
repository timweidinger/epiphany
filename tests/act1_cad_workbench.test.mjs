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
const thermolockJson = JSON.parse(
  fs.readFileSync(path.join(ROOT, "assets/thermolock82.json"), "utf8")
);

test("Exploded-view axis offsets separate all 20 ThermoLock-82 parts cleanly and re-collapse with exact zero drift", () => {
  assert.equal(sim.BOM_PARTS.length, 20, "ThermoLock-82 must contain exactly 20 components");

  const installedMap = {};
  const explodedMap = {};
  for (let i = 1; i <= 20; i++) {
    const key = "part_" + String(i).padStart(2, "0");
    const glbSpec = thermolockJson.parts[key];
    assert.ok(glbSpec, `thermolock82.json must include ${key}`);
    installedMap[i] = glbSpec.installedPos;
    explodedMap[i] = glbSpec.explodedOffset;

    // Canonical CAD_EXPLODE_AXES in sim.js must match assets/thermolock82.json exactly
    assert.deepEqual(
      sim.CAD_EXPLODE_AXES[i],
      glbSpec.explodedOffset,
      `CAD_EXPLODE_AXES[${i}] must match thermolock82.json explodedOffset`
    );
  }

  // At factor 0.0 -> exact installed coordinates
  const collapsed0 = sim.computeAllExplodedPositions(0.0, {
    installedOffsets: installedMap,
    explodedOffsets: explodedMap,
    scale: 0.72
  });

  // At factor 0.5 -> exact smoothstep midpoint (0.5)
  const mid = sim.computeAllExplodedPositions(0.5, {
    installedOffsets: installedMap,
    explodedOffsets: explodedMap,
    scale: 0.72
  });

  // At factor 1.0 -> full scaled separation
  const exploded1 = sim.computeAllExplodedPositions(1.0, {
    installedOffsets: installedMap,
    explodedOffsets: explodedMap,
    scale: 0.72
  });

  // Re-collapse back to 0.0 after full cycle -> zero floating-point drift
  const recollapsed = sim.computeAllExplodedPositions(0.0, {
    installedOffsets: installedMap,
    explodedOffsets: explodedMap,
    scale: 0.72
  });

  let nonZeroMoved = 0;
  for (let i = 1; i <= 20; i++) {
    const base = installedMap[i];
    const off = explodedMap[i];
    assert.deepEqual(collapsed0[i], base, `Part ${i} must start at exact installedPos`);
    assert.deepEqual(recollapsed[i], base, `Part ${i} must re-collapse to exact installedPos with zero drift`);

    const expectedFull = [
      base[0] + off[0] * 0.72,
      base[1] + off[1] * 0.72,
      base[2] + off[2] * 0.72
    ];
    for (let axis = 0; axis < 3; axis++) {
      assert.ok(
        Math.abs(exploded1[i][axis] - expectedFull[axis]) < 1e-12,
        `Part ${i} axis ${axis} must reach exact exploded target`
      );
      const expectedMid = base[axis] + off[axis] * 0.72 * 0.5;
      assert.ok(
        Math.abs(mid[i][axis] - expectedMid) < 1e-12,
        `Part ${i} axis ${axis} must hit smoothstep midpoint`
      );
    }

    const disp = Math.hypot(
      exploded1[i][0] - base[0],
      exploded1[i][1] - base[1],
      exploded1[i][2] - base[2]
    );
    if (i === 1) {
      assert.equal(disp, 0, "Main housing (part 1) is the fixed datum origin");
    } else {
      assert.ok(disp > 0.05, `Part ${i} must visibly separate along its assembly axis (got ${disp.toFixed(4)}m)`);
      nonZeroMoved++;
    }
  }
  assert.equal(nonZeroMoved, 19, "All 19 non-datum components must separate along their mechanical axes");

  // Out-of-bounds factors clamp cleanly
  assert.deepEqual(sim.computeExplodedPosition([1, 2, 3], [0.5, 0, 0], -0.4), [1, 2, 3]);
  assert.deepEqual(sim.computeExplodedPosition([1, 2, 3], [0.5, 0, 0], 1.8), [1.5, 2, 3]);
});

test("Engineering spec table is complete for all 20 ThermoLock-82 components (material, tolerance, torque, COGS)", () => {
  assert.equal(sim.getPartEngineeringSpec(0), null);
  assert.equal(sim.getPartEngineeringSpec(21), null);
  assert.equal(sim.getPartEngineeringSpec("bad"), null);

  let sumCogs = 0;
  for (let i = 1; i <= 20; i++) {
    const spec = sim.getPartEngineeringSpec(i);
    assert.ok(spec, `Spec must exist for part ${i}`);
    assert.equal(spec.idx, i);
    assert.equal(spec.id, "part_" + String(i).padStart(2, "0"));
    assert.ok(typeof spec.name === "string" && spec.name.length > 4, `Part ${i} needs name`);
    assert.ok(typeof spec.material === "string" && spec.material.length > 8, `Part ${i} needs material`);
    assert.match(spec.tolerance, /^\+\/- 0\.\d{3} mm$/, `Part ${i} needs precision +/- tolerance`);
    assert.ok(typeof spec.toleranceMm === "number" && spec.toleranceMm > 0 && spec.toleranceMm <= 0.1, `Part ${i} toleranceMm bounds`);
    assert.ok(typeof spec.torqueSpec === "string" && spec.torqueSpec.length > 3, `Part ${i} needs torque/fit spec`);
    assert.equal(typeof spec.torqueSpecNm, "number", `Part ${i} needs numeric torqueSpecNm`);
    assert.ok(typeof spec.unitCostUsd === "number" && spec.unitCostUsd > 0, `Part ${i} needs positive COGS`);
    assert.ok(typeof spec.axisLabel === "string" && spec.axisLabel.length > 3, `Part ${i} needs axis label`);
    assert.equal(spec.cadOffset.length, 3, `Part ${i} needs 3D cadOffset`);
    sumCogs += spec.unitCostUsd;
  }

  assert.equal(Number(sumCogs.toFixed(2)), 78.8, "Sum of all 20 component COGS must equal $78.80");
  assert.equal(sim.getTotalBomCogs(), 78.8, "getTotalBomCogs() must return exact $78.80");

  // Spot-check key mechanical fasteners & fittings
  assert.equal(sim.getPartEngineeringSpec(2).unitCostUsd, 2.4);
  assert.equal(sim.getPartEngineeringSpec(3).torqueSpecNm, 18.0);
  assert.equal(sim.getPartEngineeringSpec(4).torqueSpecNm, 18.0);
  assert.equal(sim.getPartEngineeringSpec(17).torqueSpecNm, 12.0);
  assert.equal(sim.getPartEngineeringSpec(18).torqueSpecNm, 12.0);
  assert.equal(sim.getPartEngineeringSpec(19).torqueSpecNm, 12.0);
  assert.equal(sim.getPartEngineeringSpec(20).torqueSpecNm, 18.0);
});

test("Campaign progress journey ribbon derives exact Act 1 -> Act 2 -> Act 3+ -> Tier-1 Leader progression", () => {
  // 1. Fresh Day 1 Garage state
  let s = sim.startAct1(sim.createInitialState());
  let j = sim.getCampaignJourneyProgress(s);
  assert.equal(j.totalSteps, 4);
  assert.equal(j.completedCount, 0);
  assert.equal(j.activeIndex, 0);
  assert.equal(j.steps[0].status, "active");
  assert.equal(j.steps[1].status, "locked");
  assert.equal(j.steps[2].status, "locked");
  assert.equal(j.steps[3].status, "locked");
  assert.match(j.steps[0].progressText, /0\/20 Parts Seated/);

  // 2. Complete 20-part build + 82C dyno + ship + accept Detroit Pilot PO -> Step 1 done, Step 2 active
  for (let i = 1; i <= 20; i++) {
    s = sim.installPart(s, i, 12.0).state;
  }
  j = sim.getCampaignJourneyProgress(s);
  assert.match(j.steps[0].progressText, /20\/20 Built/);
  assert.equal(j.steps[0].action, "dyno");

  s = sim.completeDynoNow(s).state;
  s = sim.packAndShipPrototype(s).state;
  s = sim.sleepAndWake(s).state;
  s = sim.answerPhone(s).state;
  s = sim.acceptPilotPO(s).state;

  j = sim.getCampaignJourneyProgress(s);
  assert.equal(j.completedCount, 1);
  assert.equal(j.activeIndex, 1);
  assert.equal(j.steps[0].status, "done");
  assert.equal(j.steps[1].status, "active");
  assert.equal(j.steps[2].status, "locked");

  // 3. Hire Act 2 Home Supply Depot day-labor crew -> Step 2 done, Step 3 active
  s = act2.depotPool(s, 42).state;
  const worker = s.act2.dailyPool.find((c) => c.id === "carlos_m");
  s = act2.negotiateWorker(s, worker.id, worker.askRate + 4).state;
  j = sim.getCampaignJourneyProgress(s);
  assert.equal(j.completedCount, 2);
  assert.equal(j.activeIndex, 2);
  assert.equal(j.steps[1].status, "done");
  assert.equal(j.steps[2].status, "active");

  // 4. Close Detroit Seed Pitch & unlock Stage 2 Factory -> Step 3 done, Step 4 active
  s.act2.closedRounds.push({ investorId: "great_lakes_angels", checkUsd: 150000 });
  s.act2.capTable.totalRaisedUsd = 150000;
  s.stage = 2;
  j = sim.getCampaignJourneyProgress(s);
  assert.equal(j.completedCount, 3);
  assert.equal(j.activeIndex, 3);
  assert.equal(j.steps[2].status, "done");
  assert.equal(j.steps[3].status, "active");

  // 5. Capture 25%+ Tier-1 OEM Market Share -> All 4 steps done!
  j = sim.getCampaignJourneyProgress(s, { oemState: { tier1MarketSharePct: 26.4 } });
  assert.equal(j.completedCount, 4);
  assert.equal(j.steps[3].status, "done");
  assert.match(j.steps[3].progressText, /Tier-1 Leader \(26\.4% Share\)/);
});

test("Strict static hygiene, zero-leak CAD wiring, and UI hooks hold across sim.js and game.html", () => {
  const files = ["sim.js", "game.html"];
  const borderLeftRe = new RegExp("border-" + "left\\s*:", "i");
  const britParts = [
    "col" + "our",
    "cen" + "tre",
    "gr" + "ey",
    "def" + "ence",
    "behav" + "iour",
    "fav" + "our",
    "arm" + "our",
    "travel" + "led",
    "cancel" + "led",
    "organ" + "ise",
    "organ" + "ising",
    "organ" + "isation",
    "real" + "ise",
    "anal" + "yse",
    "lic" + "ence",
    "neigh" + "bour",
    "hon" + "our"
  ];
  const britRe = new RegExp("\\b(" + britParts.join("|") + ")\\b", "i");

  for (const rel of files) {
    const src = fs.readFileSync(path.join(ROOT, rel), "utf8");
    assert.equal(src.includes("\u2014"), false, `${rel} must contain ZERO em dashes`);
    assert.equal(borderLeftRe.test(src), false, `${rel} must contain ZERO border-left stripes`);
    assert.equal(britRe.test(src), false, `${rel} must use American English only`);
  }

  const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  assert.ok(gameHtml.includes('id="journeyRibbon"'), "game.html must render Campaign Journey Progress Ribbon");
  assert.ok(gameHtml.includes('id="cadSpecStrip"'), "game.html must render Exploded CAD Engineering Spec Strip");
  assert.ok(gameHtml.includes('id="benchTelemetryGrid"'), "game.html must render Workbench Precision Telemetry Grid");
  assert.ok(gameHtml.includes("cadAxisGroup"), "game.html must pre-allocate zero-leak CAD brass alignment centerlines");
  assert.ok(gameHtml.includes("cadRingInst"), "game.html must use InstancedMesh for brass axis alignment rings");
  assert.ok(gameHtml.includes('"sfx_caliper_tick"'), "AudioMgr must synthesize leak-free caliper tick SFX");
  assert.ok(gameHtml.includes('"sfx_cad_explode"'), "AudioMgr must synthesize leak-free CAD explode SFX");
  assert.ok(gameHtml.includes('"sfx_cad_collapse"'), "AudioMgr must synthesize leak-free CAD collapse SFX");
  assert.ok(gameHtml.includes("getExplodedState:"), "window.__EPIPHANY__ must expose getExplodedState()");
  assert.ok(gameHtml.includes("getJourneyProgress:"), "window.__EPIPHANY__ must expose getJourneyProgress()");
  assert.ok(gameHtml.includes("inspectPart:"), "window.__EPIPHANY__ must expose inspectPart()");

  // Ensure new CAD/Journey handlers never trigger menu voice narration
  const cadBlockStart = gameHtml.indexOf("// ===================== Exploded 3D CAD Brass Centerlines");
  const cadBlockEnd = gameHtml.indexOf("// Register First-Person Interactive World Targets");
  assert.ok(cadBlockStart > 0 && cadBlockEnd > cadBlockStart, "CAD Exploded block markers present");
  assert.equal(
    gameHtml.slice(cadBlockStart, cadBlockEnd).includes("playVoice"),
    false,
    "Exploded CAD inspection must never trigger voice narration"
  );

  const journeyStart = gameHtml.indexOf("// ===================== Guided 4-Step Campaign Journey Progress Ribbon");
  const journeyEnd = gameHtml.indexOf("// ===================== HUD & Top Navigation");
  assert.ok(journeyStart > 0 && journeyEnd > journeyStart, "Journey Ribbon block markers present");
  assert.equal(
    gameHtml.slice(journeyStart, journeyEnd).includes("playVoice"),
    false,
    "Journey Ribbon interactions must never trigger voice narration"
  );
});
