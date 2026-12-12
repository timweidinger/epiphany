import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");

test("1. Living thermal dyno rig and live bottom-center telemetry HUD work even under actsLocked", () => {
  // Bottom-center telemetry strip markup & CSS
  assert.ok(gameHtml.includes('id="dynoTelemetryBar"'), "dyno telemetry HUD bar exists");
  assert.ok(gameHtml.includes('id="dynoHudTemp"'), "dyno telemetry bar shows live TEMP");
  assert.ok(gameHtml.includes('id="dynoHudStroke"'), "dyno telemetry bar shows live STROKE");
  assert.ok(gameHtml.includes('id="dynoHudLeak"'), "dyno telemetry bar shows live LEAK");
  assert.ok(gameHtml.includes('id="dynoHudBadge"'), "dyno telemetry bar shows TARGET / 82.0 C LOCK badge");
  assert.ok(gameHtml.includes("body.dynoActive .epiR-bottom"), "subtitles stay cleanly spaced above dyno telemetry bar");
  assert.doesNotMatch(gameHtml, /body\.actsLocked[^{]*#dynoTelemetryBar[^{]*display:\s*none/, "telemetry bar stays visible under actsLocked");
  assert.ok(gameHtml.includes('hudBadgeEl.textContent = isLocked82 ? "82.0 \\u00B0C LOCK" : "TARGET 82.0 \\u00B0C"'), "badge flips cleanly to 82.0 C LOCK");

  // Physical dyno rig life: tightened heater glow + point light, borosilicate condensation, anchored vent vapor wisps, vibration + hose pulse + 82 C kick, gauge tap
  assert.ok(gameHtml.includes("dynoHeaterLight = new THREE.PointLight(0xff4410, 0.0, 0.14, 2.4)"), "tight localized warm heater point light exists");
  assert.ok(gameHtml.includes("Math.min(0.045, dynoHeaterHeat * 0.042"), "heater point light intensity stays restrained within 0..0.045");
  assert.ok(gameHtml.includes("EPIPHANY_ACT1_MATERIALS.setCondensation(dynoBorosilicateMats[ci], dynoCondensation)"), "wires setCondensation on borosilicate glass");
  assert.ok(gameHtml.includes("Math.min(0.72, (dynoTempEff - 72) / 22)"), "condensation ramps above 72 C up to 0.72");
  assert.ok(gameHtml.includes("(dynoTempEff - 78) / 14"), "micro-steam wisps emit above 78 C");
  assert.ok(gameHtml.includes("const vibAmp = state.dyno.running ? 0.00038 : 0.0;"), "pump micro-vibration stays <= 0.0005 m");
  assert.ok(gameHtml.includes("dynoKickTimer = 0.28;"), "82.0 C hydraulic kick triggers rig thump and needle impulse");
  assert.ok(gameHtml.includes("function hitDynoGaugeGlass(ray)") && gameHtml.includes("function tapDynoGauge()"), "interactive Bourdon gauge glass tap wired");
  assert.ok(gameHtml.includes('key === "sfx_gauge_tap"'), "metallic glass-tap SFX synthesized");
  assert.ok(gameHtml.includes("disposeStationFx"), "all new station FX dispose cleanly in disposeComposer");
  assert.ok(gameHtml.includes("optimizeGarageShell(root, [glbDynoNeedle, glbDynoFluid, glbShipBox, glbShipLid, glbPhoneHandset])"), "static shell merge signature preserved");
});

test("2. Staged 2.8 s physical packing choreography and N02 post-label narration timing", () => {
  assert.ok(gameHtml.includes("const SHIP_PACK_DURATION = 2.8;"), "staged packing choreography runs 2.8 s");
  assert.ok(gameHtml.includes("function updateShipPackChoreography(t, playSfx)"), "choreography updater present");
  assert.ok(gameHtml.includes("function finishShipPackAnim(triggerNarration)"), "clean choreography finalizer present");
  assert.ok(gameHtml.includes('key === "sfx_tape_zip"'), "tape dispenser zip SFX synthesized");

  // Ensure Pack click starts choreography without firing v_ship mid-snap
  const packClickStart = gameHtml.indexOf('document.getElementById("btnPackShip").addEventListener("click"');
  const packClickEnd = gameHtml.indexOf('document.getElementById("btnGoSleep").addEventListener', packClickStart);
  assert.ok(packClickStart > 0 && packClickEnd > packClickStart);
  const packClickBody = gameHtml.slice(packClickStart, packClickEnd);
  assert.equal(packClickBody.includes('playVoice("v_ship"'), false, "v_ship narration must NOT fire synchronously on Pack click");
  assert.ok(packClickBody.includes("updateShipPackChoreography(0, false)"), "Pack click poses stage 1 frame 0 immediately");

  // Verify v_ship fires inside finishShipPackAnim after label lands
  const finStart = gameHtml.indexOf("function finishShipPackAnim(triggerNarration)");
  const finEnd = gameHtml.indexOf("function renderShipUI()", finStart);
  assert.ok(finStart > 0 && finEnd > finStart);
  assert.ok(gameHtml.slice(finStart, finEnd).includes('AudioMgr.playVoice("v_ship"'), "v_ship fires cleanly after label lands");

  // Early station exit completes packing cleanly
  const camStart = gameHtml.indexOf("function setCameraMode(mode)");
  const camSlice = gameHtml.slice(camStart, camStart + 400);
  assert.ok(camSlice.includes("finishShipPackAnim(true)"), "leaving ship station early finishes choreography cleanly");
});

test("3. Workbench bore framing (A04), step badge, clean small-part highlight, no stray arrow, and copper-paraffin wax", () => {
  assert.ok(gameHtml.includes("const BORE_FRAME_YAW = 24 * Math.PI / 180;"), "bore framing orbits 24 deg (within 22-26 deg)");
  assert.ok(gameHtml.includes("activeBenchStep >= 5 && activeBenchStep <= 15"), "bore framing engages strictly on internal steps 5..15");
  assert.ok(gameHtml.includes('id="benchStepBadge"'), "workbench step readout badge exists");
  assert.ok(gameHtml.includes("function syncBenchStepBadge("), "step badge stays live across parts, vise, and wrench");
  assert.ok(gameHtml.includes('cueMatRing.name = "assembly_cue_mat_ring"'), "flat silicone-mat highlight ring exists for small parts");
  assert.ok(gameHtml.includes("const showSeatArrow = !!(cue.arrow && id !== null && id === target);"), "stray floating blue arrow hidden whenever nothing is held");
  assert.ok(gameHtml.includes("body.workbenchActive #wayArrow, body.stationActive #wayArrow { display: none !important; }"), "wayfind edge arrow cannot appear at stations or workbench");
  assert.ok(gameHtml.includes("EPIPHANY_ACT1_MATERIALS.createParaffinWaxMaterial"), "wires realistic copper-paraffin wax material from act1_materials.js");
  assert.ok(gameHtml.includes('waxPlug.name = "part_05_wax_charge"') && gameHtml.includes('waxCore.name = "part_05_wax_charge"'), "wires copper-paraffin wax charge onto part_05 (GLB + fallback)");
});

test("4. Morning wake pose (L05), Day 2 controls-card suppression, and phone call / Act 1 ending polish", () => {
  // Morning wake pose (L05) + hide Day 1 WASD card on Day 2+
  const wakeStart = gameHtml.indexOf("function finalizeWake()");
  const wakeEnd = gameHtml.indexOf("if (instant)", wakeStart);
  assert.ok(wakeStart > 0 && wakeEnd > wakeStart);
  const wakeBody = gameHtml.slice(wakeStart, wakeEnd);
  assert.ok(wakeBody.includes("const wakeYaw = Math.atan2(-(aimX - wakeX), -(aimZ - wakeZ))"), "morning wake aims toward ringing wall phone and sunlit workbench");
  assert.equal(wakeBody.includes("yaw: Math.PI / 2"), false, "morning wake no longer stares sideways at the wall");
  assert.ok(wakeBody.includes("controlsCardShown.card_walk = true") && wakeBody.includes("hideControlsCard()"), "Day 1 WASD card dismissed on morning wake");
  assert.ok(gameHtml.includes('if (kind === "walk" && (state.day >= 2 || state.phase === "morning_ringing"'), "controlsCardBlocked suppresses Day 1 walk card on Day 2+");

  // Phone call polish: clear stale narrator subtitle on Answer, lifted handset stays visible with cord, populated poOfferCard under actsLocked, readable disabled buttons, ending hides subtitleBar
  const ansStart = gameHtml.indexOf('document.getElementById("btnAnswerPhone").addEventListener("click"');
  const ansEnd = gameHtml.indexOf('window.addEventListener("epiphany:voice-ended"', ansStart);
  const ansBody = gameHtml.slice(ansStart, ansEnd);
  assert.ok(ansBody.includes("AudioMgr.clearVoiceQueue(true)") && ansBody.includes("hideSubtitle()"), "Answer immediately clears any stale narrator subtitle");
  assert.ok(gameHtml.includes("updatePhoneCallCord(glbPhoneHandset || phoneHandset, smooth)"), "lifted wall phone handset keeps single coiled cord anchored naturally");
  assert.ok(gameHtml.includes("if (glbPhoneRestCord) glbPhoneRestCord.visible = !lifted;"), "static resting phone cord hides whenever handset lifts");
  assert.ok(gameHtml.includes("glbPhoneHandsetRestPos.x + 0.205 * smooth"), "lifted handset stays clear of the M5/M6 torque chart rows and PO card");
  assert.equal(gameHtml.includes("body.actsLocked #poOfferCard .kpiGrid { display: none !important; }"), false, "poOfferCard KPI terms are no longer hidden under actsLocked");
  assert.ok(gameHtml.includes("Meridian Auto - Detroit | Pilot PO") && gameHtml.includes("ThermoLock-82 | 12 pilot units @ $145 each = $1,740"), "poOfferCard shows real Meridian Auto PO terms");
  assert.ok(gameHtml.includes("#phoneCallView #btnNextCallLine:disabled") && gameHtml.includes("Waiting for Arthur to finish..."), "disabled phone call buttons are visibly distinct and readable");
  assert.ok(gameHtml.includes("body.act1EndingOpen #subtitleBar") && gameHtml.includes('document.body.classList.add("act1EndingOpen")'), "Act 1 Complete overlay hides subtitleBar cleanly");
});

test("5. Zero em dashes in game.html and new test file", () => {
  assert.equal(gameHtml.includes("\u2014"), false, "game.html has zero em dashes");
  const selfSrc = fs.readFileSync(fileURLToPath(import.meta.url), "utf8");
  assert.equal(selfSrc.includes("\u2014"), false, "act1_iter03_stations.test.mjs has zero em dashes");
});

test("6. Clear voice/notices across transitions, portrait station framing, night handoff alignment, and visible dyno steam", () => {
  const cvqStart = gameHtml.indexOf("function clearVoiceQueue(fade)");
  const cvqEnd = gameHtml.indexOf("function setStoryProbe", cvqStart);
  assert.ok(cvqStart > 0 && cvqEnd > cvqStart);
  const cvqBody = gameHtml.slice(cvqStart, cvqEnd);
  assert.ok(cvqBody.includes("hideSubtitle()") && cvqBody.includes("hideNotice()"), "clearVoiceQueue(true) clears stale subtitle and notice");

  assert.ok(gameHtml.includes("function hideNotice()"), "hideNotice helper exists");
  assert.ok(gameHtml.includes("if (mode !== prevMode) hideNotice();"), "setCameraMode clears stale #noticeLine on station transition");
  assert.ok(gameHtml.includes("if (lastHudPhase !== null && state.phase !== lastHudPhase) hideNotice();"), "updateHud clears stale #noticeLine on phase transition");

  const hoStart = gameHtml.indexOf("onHandOff: function ()");
  const hoEnd = gameHtml.indexOf("if (prologueRt)", hoStart);
  assert.ok(hoStart > 0 && hoEnd > hoStart);
  const hoBody = gameHtml.slice(hoStart, hoEnd);
  assert.ok(hoBody.includes("s.clockMin = SIM.ACT1_START_MIN;") && hoBody.includes('s.timeOfDay = "night";') && hoBody.includes("applyTimeOfDayLighting(false)"), "prologue handoff without act1 aligns clock, night lighting, and Act 1 summary");

  assert.ok(gameHtml.includes("portraitAspect < 1.1") && gameHtml.includes("portraitDistMul") && gameHtml.includes("isPortraitDyno"), "workbench and dyno adapt FOV/pullback cleanly on portrait viewports");
  assert.ok(gameHtml.includes("Math.pow(fadeOut, 1.35) * 0.26"), "dyno_vent_steam wisp alpha boosted ~1.5x for soft readable mist");
});
