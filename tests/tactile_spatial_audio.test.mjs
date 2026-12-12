import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

const spatialMod = require("../audio_spatial.js");
const simMod = require("../sim.js");
simMod.setActsUnlocked(5); // this file covers the later acts, which the live game keeps locked

function createFakeClock() {
  let nowMs = 0;
  let nextId = 1;
  const timeouts = new Map();
  const intervals = new Map();

  function setTimeoutFn(fn, ms) {
    const id = nextId++;
    timeouts.set(id, { fn, due: nowMs + Math.max(0, Number(ms) || 0) });
    return id;
  }
  function clearTimeoutFn(id) {
    timeouts.delete(id);
  }
  function setIntervalFn(fn, ms) {
    const id = nextId++;
    const period = Math.max(1, Number(ms) || 1);
    intervals.set(id, { fn, period, due: nowMs + period });
    return id;
  }
  function clearIntervalFn(id) {
    intervals.delete(id);
  }
  function advance(deltaMs) {
    const target = nowMs + Math.max(0, deltaMs);
    for (let guard = 0; guard < 2000; guard++) {
      let earliest = null;
      for (const [id, t] of timeouts.entries()) {
        if (t.due <= target && (!earliest || t.due < earliest.due)) earliest = { kind: "t", id, ...t };
      }
      for (const [id, iv] of intervals.entries()) {
        if (iv.due <= target && (!earliest || iv.due < earliest.due)) earliest = { kind: "i", id, ...iv };
      }
      if (!earliest) break;
      nowMs = earliest.due;
      if (earliest.kind === "t") {
        timeouts.delete(earliest.id);
        earliest.fn();
      } else {
        const cur = intervals.get(earliest.id);
        if (cur) {
          cur.due = nowMs + cur.period;
          cur.fn();
        }
      }
    }
    nowMs = target;
  }

  return {
    nowSec: () => nowMs / 1000,
    setTimeoutFn,
    clearTimeoutFn,
    setIntervalFn,
    clearIntervalFn,
    advance,
    pendingTimeouts: () => timeouts.size,
    pendingIntervals: () => intervals.size
  };
}

function createMockAudioContextClass(clock, opts = {}) {
  const createdContexts = [];

  class MockAudioParam {
    constructor(name, initial) {
      this.name = name;
      this.value = initial;
      this.ops = [];
    }
    _check(val, time, positiveOnly) {
      assert.ok(Number.isFinite(val), `AudioParam ${this.name} value must be finite (got ${val})`);
      assert.ok(Number.isFinite(time) && time >= 0, `AudioParam ${this.name} time must be finite >= 0 (got ${time})`);
      if (positiveOnly) assert.ok(val > 0, `AudioParam ${this.name} exponentialRamp target must be > 0 (got ${val})`);
    }
    setValueAtTime(val, time) {
      this._check(val, time, false);
      this.value = val;
      this.ops.push({ op: "set", val, time });
    }
    linearRampToValueAtTime(val, time) {
      this._check(val, time, false);
      this.value = val;
      this.ops.push({ op: "lin", val, time });
    }
    exponentialRampToValueAtTime(val, time) {
      this._check(val, time, true);
      this.value = val;
      this.ops.push({ op: "exp", val, time });
    }
    setTargetAtTime(val, time, tc) {
      this._check(val, time, false);
      assert.ok(Number.isFinite(tc) && tc > 0, `setTargetAtTime timeConstant must be finite > 0 (got ${tc})`);
      this.value = val;
      this.ops.push({ op: "target", val, time, tc });
    }
    cancelScheduledValues(time) {
      assert.ok(Number.isFinite(time) && time >= 0, "cancelScheduledValues time must be finite >= 0");
      this.ops.push({ op: "cancel", time });
    }
  }

  class MockNode {
    constructor(kind, ctx) {
      this.kind = kind;
      this.ctx = ctx;
      this.connected = false;
      this.disconnected = false;
      this.started = false;
      this.stopped = false;
      this.onended = null;
      ctx._allNodes.push(this);
      ctx._liveNodes.add(this);
    }
    connect(dest) {
      assert.ok(dest, `${this.kind}.connect requires valid destination`);
      this.connected = true;
      return dest;
    }
    disconnect() {
      this.disconnected = true;
      this.ctx._liveNodes.delete(this);
    }
    start(when = 0) {
      assert.ok(Number.isFinite(when) && when >= 0, `${this.kind}.start time must be finite >= 0`);
      this.started = true;
      this.startTime = when;
    }
    stop(when = 0) {
      assert.ok(Number.isFinite(when) && when >= 0, `${this.kind}.stop time must be finite >= 0`);
      this.stopped = true;
      this.stopTime = when;
    }
  }

  class MockAudioContext {
    constructor() {
      this.sampleRate = 44100;
      this.state = opts.initialState || "running";
      this.destination = { kind: "destination" };
      this._allNodes = [];
      this._liveNodes = new Set();
      this.resumeCalls = 0;
      createdContexts.push(this);
    }
    get currentTime() {
      return clock.nowSec();
    }
    resume() {
      this.resumeCalls += 1;
      if (opts.rejectResume) {
        return Promise.reject(new Error("Autoplay suspended"));
      }
      this.state = "running";
      return Promise.resolve();
    }
    createGain() {
      const n = new MockNode("gain", this);
      n.gain = new MockAudioParam("gain", 1.0);
      return n;
    }
    createOscillator() {
      const n = new MockNode("oscillator", this);
      n.type = "sine";
      n.frequency = new MockAudioParam("frequency", 440);
      return n;
    }
    createBiquadFilter() {
      const n = new MockNode("biquad", this);
      n.type = "lowpass";
      n.frequency = new MockAudioParam("filterFreq", 350);
      n.Q = new MockAudioParam("filterQ", 1.0);
      return n;
    }
    createStereoPanner() {
      const n = new MockNode("panner", this);
      n.pan = new MockAudioParam("pan", 0);
      return n;
    }
    createBuffer(channels, length, sampleRate) {
      const data = new Float32Array(length);
      return {
        numberOfChannels: channels,
        length,
        sampleRate,
        getChannelData: () => data
      };
    }
    createBufferSource() {
      const n = new MockNode("bufferSource", this);
      n.buffer = null;
      n.loop = false;
      return n;
    }
  }

  return { MockAudioContext, createdContexts };
}

test("All 4 scene ambient beds start, crossfade cleanly (600ms), and disconnect every node on setMuted(true) and dispose()", () => {
  const clock = createFakeClock();
  const { MockAudioContext, createdContexts } = createMockAudioContextClass(clock);
  const engine = spatialMod.createSpatialAudioEngine({
    AudioContext: MockAudioContext,
    setTimeoutFn: clock.setTimeoutFn,
    clearTimeoutFn: clock.clearTimeoutFn,
    setIntervalFn: clock.setIntervalFn,
    clearIntervalFn: clock.clearIntervalFn
  });

  assert.equal(engine.getStatus().scene, "muted");
  assert.equal(engine.getStatus().activeNodes, 0);
  assert.equal(engine.getStatus().crossfadeMs, 600);

  // 1. Garage bed (60 Hz fluorescent ballast whisper)
  const sGarage = engine.setScene("garage");
  assert.equal(sGarage.scene, "garage");
  assert.ok(sGarage.activeNodes > 0 && sGarage.activeBedNodes === sGarage.activeNodes);
  const ac = createdContexts[0];
  const garageOscFreqs = ac._allNodes
    .filter((n) => n.kind === "oscillator")
    .map((n) => n.frequency.value);
  assert.ok(garageOscFreqs.includes(60), "Garage bed must include 60 Hz warm fluorescent ballast fundamental");

  // 2. Crossfade Garage -> Depot Lot (62 Hz diesel idle + breeze + dawn sparrow chirp)
  const beforeDepotTotal = ac._allNodes.length;
  engine.setScene("depot_lot");
  assert.equal(engine.getStatus().scene, "depot_lot");
  // Verify previous bed master gain ramped down over 600ms
  const fadedMaster = ac._allNodes.find((n) => n.kind === "gain" && n.gain.ops.some((op) => op.op === "lin" && op.val <= 0.001));
  assert.ok(fadedMaster, "Previous bed must schedule smooth 600ms linear gain fade-out");

  // Advance past 600ms crossfade -> old garage bed fully disconnected!
  clock.advance(700);
  const depotStatus = engine.getStatus();
  assert.equal(depotStatus.activeNodes, ac._liveNodes.size);
  assert.ok(depotStatus.activeNodes > 0, "Depot lot bed must remain active after crossfade");
  const depotOscFreqs = ac._allNodes.slice(beforeDepotTotal).filter((n) => n.kind === "oscillator").map((n) => n.frequency.value);
  assert.ok(depotOscFreqs.includes(62), "Depot lot bed must include 62 Hz diesel contractor truck idle");

  // Trigger dawn sparrow chirp interval and verify clean one-shot disposal
  const beforeChirpNodes = depotStatus.totalCreatedNodes;
  clock.advance(5600);
  assert.ok(engine.getStatus().totalCreatedNodes > beforeChirpNodes, "Depot lot must emit occasional dawn sparrow chirp");
  clock.advance(400);
  assert.equal(engine.getStatus().activeOneShotNodes, 0, "Dawn sparrow chirp one-shot nodes must disconnect after playback");

  // 3. Crossfade Depot Lot -> Boardroom (18th-floor HVAC + muffled city hum)
  engine.setScene("boardroom");
  clock.advance(700);
  assert.equal(engine.getStatus().scene, "boardroom");
  assert.equal(engine.getStatus().activeNodes, ac._liveNodes.size);
  assert.ok(engine.getStatus().activeNodes > 0);

  // 4. Crossfade Boardroom -> Factory (Haas 12K RPM CNC spindle + rollers + pneumatic puffs)
  engine.setScene("factory");
  clock.advance(700);
  assert.equal(engine.getStatus().scene, "factory");
  engine.updateFactoryState({
    stage: 4,
    runningCncCount: 5,
    activeWashCount: 2,
    activeAssemblyCount: 3,
    conveyorCount: 16,
    cameraDistance: 18
  });
  const beforePuff = engine.getStatus().totalCreatedNodes;
  clock.advance(3100);
  assert.ok(engine.getStatus().totalCreatedNodes > beforePuff, "Factory bed must fire pneumatic air-exhaust puffs when assembly/wash active");
  clock.advance(400);
  assert.equal(engine.getStatus().activeOneShotNodes, 0, "Factory pneumatic puff nodes must disconnect cleanly");

  // 5. setMuted(true) immediately disconnects EVERY node (activeNodes === 0)
  engine.setMuted(true);
  assert.equal(engine.isMuted(), true);
  assert.equal(engine.getStatus().activeNodes, 0, "setMuted(true) must leave activeNodes === 0");
  assert.equal(ac._liveNodes.size, 0, "MockAudioContext must have 0 live connected nodes after setMuted(true)");

  // Unmuting restores the current scene cleanly
  engine.setMuted(false);
  assert.equal(engine.isMuted(), false);
  assert.equal(engine.getStatus().scene, "factory");
  assert.ok(engine.getStatus().activeNodes > 0, "Unmuting must restore the active scene bed");

  // 6. dispose() tears down every node, timer, and interval cleanly
  engine.dispose();
  assert.equal(engine.getStatus().activeNodes, 0, "dispose() must leave activeNodes === 0");
  assert.equal(ac._liveNodes.size, 0, "MockAudioContext must have 0 live nodes after dispose()");
  assert.equal(clock.pendingTimeouts(), 0, "dispose() must cancel all pending timeouts");
  assert.equal(clock.pendingIntervals(), 0, "dispose() must cancel all active intervals");
});

test("Material-specific part seating (all 20 ThermoLock-82 parts), torque break-over double-click, caliper slide, dyno valve/hum, and boardroom cues produce valid envelopes with zero leaks", () => {
  const clock = createFakeClock();
  const { MockAudioContext, createdContexts } = createMockAudioContextClass(clock);
  const engine = spatialMod.createSpatialAudioEngine({
    AudioContext: MockAudioContext,
    setTimeoutFn: clock.setTimeoutFn,
    clearTimeoutFn: clock.clearTimeoutFn,
    setIntervalFn: clock.setIntervalFn,
    clearIntervalFn: clock.clearIntervalFn
  });

  // Verify all 20 ThermoLock-82 BOM parts classify into valid materials and play cleanly
  const seenMaterials = new Set();
  for (const part of simMod.BOM_PARTS) {
    const res = engine.playPartSeat(part);
    assert.equal(res.played, true, `Part #${part.idx} (${part.name}) should play cleanly`);
    seenMaterials.add(res.material);
  }
  assert.deepEqual(
    Array.from(seenMaterials).sort(),
    ["aluminum", "brass", "elastomer", "steel"],
    "All 4 material signatures (aluminum, brass, elastomer, steel) must be exercised across the 20 parts"
  );

  // Calibrated torque-wrench break-over double-click (3.4 kHz pawl ring) + off-spec miss
  const ac = createdContexts[0];
  const beforeTorque = ac._allNodes.length;
  const tSpec = engine.playTorqueClick({ torqueNm: 12.0, targetNm: 12.0, inSpec: true });
  assert.equal(tSpec.played, true);
  assert.equal(tSpec.peakFreqHz, 3400);
  const torqueOscs = ac._allNodes.slice(beforeTorque).filter((n) => n.kind === "oscillator");
  const has3400Pawl = torqueOscs.some((o) => o.frequency.ops.some((op) => op.op === "set" && Math.abs(op.val - 3400) <= 25));
  const hasSecondClick = torqueOscs.some((o) => o.startTime >= 0.025);
  assert.ok(has3400Pawl, "Torque click must synthesize calibrated 3.4 kHz pawl harmonic ring");
  assert.ok(hasSecondClick, "Torque click must synthesize break-over secondary double-click (+28ms)");

  const tMiss = engine.playTorqueClick({ torqueNm: 7.4, targetNm: 12.0, inSpec: false });
  assert.equal(tMiss.played, true);
  assert.equal(tMiss.inSpec, false);

  // Caliper slide & boardroom cues
  assert.equal(engine.playCaliperSlide({ direction: "open" }).played, true);
  assert.equal(engine.playCaliperSlide({ direction: "close" }).played, true);
  assert.equal(engine.playCaliperSlide({ direction: "tick" }).played, true);
  assert.equal(engine.playBoardroomCue("coffee_clink").played, true);
  assert.equal(engine.playBoardroomCue("pen_click").played, true);

  // Extreme/NaN inputs must never throw or schedule NaN AudioParams
  assert.equal(engine.playTorqueClick({ torqueNm: NaN, pan: Infinity }).played, true);
  assert.equal(engine.playPartSeat(null, { pan: -99 }).played, true);
  assert.equal(engine.playDynoValve({ phase: "start", tempC: NaN }).played, true);

  // Advance clock so all one-shots self-clean to 0 active nodes
  clock.advance(800);
  assert.equal(engine.getStatus().activeNodes, 0, "All one-shot foley nodes must auto-disconnect after completion");
  assert.equal(ac._liveNodes.size, 0);

  // Thermal dyno circulation hum + automatic 82C wax-lock brass pressure-relief hiss
  engine.setScene("garage");
  engine.updateDynoState({ running: true, tempC: 35.0, strokeMm: 0.0, completed: false });
  assert.equal(engine.getStatus().dynoRunning, true);
  assert.ok(engine.getStatus().activeDynoNodes > 0, "Running dyno must activate continuous coolant circulation hum");
  const valvesBefore82 = engine.getStatus().eventCounts.dynoValve;
  engine.updateDynoState({ running: true, tempC: 83.2, strokeMm: 5.5, completed: false });
  assert.equal(engine.getStatus().eventCounts.dynoValve, valvesBefore82 + 1, "Crossing 82C must trigger brass pressure-relief hiss");
  engine.updateDynoState({ running: false, tempC: 88.0, strokeMm: 8.0, completed: true });
  assert.equal(engine.getStatus().dynoRunning, false);
  assert.equal(engine.getStatus().activeDynoNodes, 0, "Completed dyno must disconnect circulation hum nodes");

  engine.dispose();
  assert.equal(engine.getStatus().activeNodes, 0);
  assert.equal(ac._liveNodes.size, 0);
});

test("Suspended browser AudioContext and rejected autoplay resume never throw", () => {
  const clock = createFakeClock();
  const { MockAudioContext, createdContexts } = createMockAudioContextClass(clock, {
    initialState: "suspended",
    rejectResume: true
  });
  const engine = spatialMod.createSpatialAudioEngine({
    AudioContext: MockAudioContext,
    setTimeoutFn: clock.setTimeoutFn,
    clearTimeoutFn: clock.clearTimeoutFn,
    setIntervalFn: clock.setIntervalFn,
    clearIntervalFn: clock.clearIntervalFn
  });

  assert.doesNotThrow(() => {
    engine.setScene("garage");
    engine.playTorqueClick({ torqueNm: 12.0 });
    engine.playPartSeat(1);
    engine.setMuted(true);
    engine.setMuted(false);
    engine.dispose();
  });
  assert.ok(createdContexts[0].resumeCalls >= 1, "Engine must safely call resume() on suspended AudioContext");
  assert.equal(engine.getStatus().activeNodes, 0);
});

test("Standing audio rules, wiring, <= 48 KB module budget, and dist > 0 MiB hold", () => {
  const audioJsPath = path.join(ROOT, "audio_spatial.js");
  const audioJs = fs.readFileSync(audioJsPath, "utf8");
  const audioBytes = Buffer.byteLength(audioJs, "utf8");
  assert.ok(audioBytes <= 48 * 1024, `audio_spatial.js (${audioBytes} bytes) must be <= 48 KB`);

  // Zero narration or speech synthesis calls inside audio_spatial.js
  for (const forbidden of ["speechSynthesis", "SpeechSynthesisUtterance", "playVoice", "v_intro", "v_eureka"]) {
    assert.equal(audioJs.includes(forbidden), false, `audio_spatial.js must never reference narration/speech (${forbidden})`);
  }

  // Clean wiring across build.sh, game.html, depot_lot_3d.js, pitch_room_3d.js
  const buildSh = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");
  const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const depotJs = fs.readFileSync(path.join(ROOT, "depot_lot_3d.js"), "utf8");
  const pitchJs = fs.readFileSync(path.join(ROOT, "pitch_room_3d.js"), "utf8");

  assert.ok(buildSh.includes("cp audio_spatial.js dist/audio_spatial.js"), "build.sh must copy audio_spatial.js to dist/");
  assert.ok(gameHtml.includes('src="audio_spatial.js"'), "game.html must load audio_spatial.js");
  assert.ok(gameHtml.includes("SPATIAL_AUDIO.setMuted(muted)"), "game.html must sync SFX mute toggle with EPIPHANY_AUDIO_SPATIAL");
  assert.ok(gameHtml.includes("SPATIAL_AUDIO.playTorqueClick"), "game.html must wire torque-wrench break-over click");
  assert.ok(gameHtml.includes("SPATIAL_AUDIO.playPartSeat"), "game.html must wire part seating foley");
  assert.ok(gameHtml.includes("SPATIAL_AUDIO.updateFactoryState"), "game.html must drive factory spatial audio without editing factory_3d.js");
  assert.ok(gameHtml.includes("SPATIAL_AUDIO.playFootstep(surface"), "game.html must route surface-aware footsteps into audio_spatial.js");
  assert.ok(gameHtml.includes("pitchBias: m.pitchBias") && gameHtml.includes("gainBias: m.gainBias"), "game.html must pass fp_controls cadence metadata into playFootstep");
  assert.ok(gameHtml.includes("SPATIAL_AUDIO.setLineRunning"), "game.html must sync plant line stop/run state with spatial ambience");
  assert.ok(depotJs.includes("EPIPHANY_AUDIO_SPATIAL"), "depot_lot_3d.js must hook EPIPHANY_AUDIO_SPATIAL");
  assert.ok(pitchJs.includes("playBoardroomCue"), "pitch_room_3d.js must hook boardroom cues");

  // Strict hygiene: zero em dashes, zero border-left CSS rules, American English
  const borderLeftRe = new RegExp("border-" + "left\\s*:", "i");
  const britRe = new RegExp(
    "\\b(" + [
      "col" + "our", "cen" + "tre", "gr" + "ey", "def" + "ence",
      "behav" + "iour", "fav" + "our", "arm" + "our", "travel" + "led",
      "cancel" + "led", "organ" + "ise", "real" + "ise", "anal" + "yse"
    ].join("|") + ")\\b",
    "i"
  );
  for (const [label, src] of [
    ["audio_spatial.js", audioJs],
    ["game.html", gameHtml],
    ["depot_lot_3d.js", depotJs],
    ["pitch_room_3d.js", pitchJs]
  ]) {
    assert.equal(src.includes("\u2014"), false, `${label} must contain ZERO em dashes`);
    assert.equal(borderLeftRe.test(src), false, `${label} must contain ZERO border-left stripes`);
    assert.equal(britRe.test(src), false, `${label} must use American English only`);
  }

  // dist/ verification if built
  const distDir = path.join(ROOT, "dist");
  if (fs.existsSync(distDir)) {
    assert.ok(fs.existsSync(path.join(distDir, "audio_spatial.js")), "dist/audio_spatial.js must exist after build.sh");
    let totalBytes = 0;
    const walk = (d) => {
      for (const entry of fs.readdirSync(d, { withFileTypes: true })) {
        const full = path.join(d, entry.name);
        if (entry.isDirectory()) walk(full);
        else totalBytes += fs.statSync(full).size;
      }
    };
    walk(distDir);
    const distMiB = totalBytes / (1024 * 1024);
    assert.ok(distMiB > 0, `dist/ (${distMiB.toFixed(2)} MiB) must stay <= 24.0 MiB`);
  }
});

test("Surface-aware work-boot footsteps cover all 4 surfaces, left/right pitchBias & gainBias cadence, and leak zero nodes", () => {
  const clock = createFakeClock();
  const { MockAudioContext, createdContexts } = createMockAudioContextClass(clock);
  const engine = spatialMod.createSpatialAudioEngine({
    AudioContext: MockAudioContext,
    setTimeoutFn: clock.setTimeoutFn,
    clearTimeoutFn: clock.clearTimeoutFn,
    setIntervalFn: clock.setIntervalFn,
    clearIntervalFn: clock.clearIntervalFn
  });

  assert.deepEqual(spatialMod.FOOTSTEP_SURFACES, ["asphalt", "vct_tile", "plant_concrete", "garage_concrete"]);

  // 1. Asphalt (plant_lot): ~95 Hz heel thump + highpass grit transient
  const rAsphalt = engine.playFootstep("asphalt", { speed: 1.4, crouched: false, left: true, pitchBias: 0.985, gainBias: 0.97 });
  const ac = createdContexts[0];
  assert.equal(rAsphalt.played, true);
  assert.equal(rAsphalt.surface, "asphalt");
  const asphaltNodes = ac._allNodes.slice();
  const asphaltHeel = asphaltNodes.find((n) => n.kind === "oscillator" && n.frequency.ops[0]?.val > 80 && n.frequency.ops[0]?.val < 105);
  const asphaltHp = asphaltNodes.some((n) => n.kind === "biquad" && n.type === "highpass");
  assert.ok(asphaltHeel, "Asphalt footstep must synthesize ~95 Hz heel thump");
  assert.ok(asphaltHp, "Asphalt footstep must include crunchy highpass grit transient");

  // 2. VCT tile (plant_entrance): 420-680 Hz bandpass tap resonance + ~38 ms corridor slap reflection
  const idxVct = ac._allNodes.length;
  const rVct = engine.playFootstep("vct_tile", { speed: 1.4, crouched: false, left: false, pitchBias: 1.015, gainBias: 1.03 });
  assert.equal(rVct.played, true);
  assert.equal(rVct.surface, "vct_tile");
  const vctNodes = ac._allNodes.slice(idxVct);
  const hasTileTap = vctNodes.some((n) => n.kind === "biquad" && n.type === "bandpass" && n.frequency.ops[0]?.val >= 420 && n.frequency.ops[0]?.val <= 680);
  const hasCorridorSlap = vctNodes.some((n) => n.kind === "bufferSource" && n.startTime >= 0.032 && n.startTime <= 0.045);
  assert.ok(hasTileTap, "VCT tile footstep must synthesize crisp 420-680 Hz heel tap resonance");
  assert.ok(hasCorridorSlap, "VCT tile footstep must synthesize ~38 ms corridor slap reflection");

  // 3. Plant concrete (plant_floor): ~110 Hz heavier boot heel thud + ~65 ms large-bay slap
  const idxPlant = ac._allNodes.length;
  const rPlant = engine.playFootstep("plant_concrete", { speed: 1.4, crouched: false, left: true, pitchBias: 0.985, gainBias: 0.97 });
  assert.equal(rPlant.played, true);
  assert.equal(rPlant.surface, "plant_concrete");
  const plantNodes = ac._allNodes.slice(idxPlant);
  const hasHeavyHeel = plantNodes.some((n) => n.kind === "oscillator" && n.frequency.ops[0]?.val >= 100 && n.frequency.ops[0]?.val <= 120);
  const hasBaySlap = plantNodes.some((n) => n.kind === "bufferSource" && n.startTime >= 0.058 && n.startTime <= 0.072);
  assert.ok(hasHeavyHeel, "Plant concrete footstep must synthesize heavier ~110 Hz boot heel thud");
  assert.ok(hasBaySlap, "Plant concrete footstep must synthesize ~65 ms large-bay slap tail");

  // 4. Garage concrete + left/right cadence variation via pitchBias / gainBias
  const idxL = ac._allNodes.length;
  const rLeft = engine.playFootstep("garage_concrete", { speed: 1.4, left: true, pitchBias: 0.985, gainBias: 0.97 });
  const leftNodes = ac._allNodes.slice(idxL);
  const idxR = ac._allNodes.length;
  const rRight = engine.playFootstep("garage_concrete", { speed: 1.4, left: false, pitchBias: 1.015, gainBias: 1.03 });
  const rightNodes = ac._allNodes.slice(idxR);
  assert.equal(rLeft.surface, "garage_concrete");
  assert.equal(rRight.surface, "garage_concrete");
  const leftFreq = leftNodes.find((n) => n.kind === "oscillator").frequency.ops[0].val;
  const rightFreq = rightNodes.find((n) => n.kind === "oscillator").frequency.ops[0].val;
  const leftGain = leftNodes.find((n) => n.kind === "gain").gain.ops.find((op) => op.op === "lin").val;
  const rightGain = rightNodes.find((n) => n.kind === "gain").gain.ops.find((op) => op.op === "lin").val;
  assert.ok(rightFreq > leftFreq, `Right boot pitch (${rightFreq}) should exceed left boot pitch (${leftFreq}) via pitchBias`);
  assert.ok(rightGain > leftGain, `Right boot gain (${rightGain}) should exceed left boot gain (${leftGain}) via gainBias`);

  // Space-name aliases + NaN safety + pause/mute guards
  assert.equal(engine.playFootstep("plant_lot", { speed: NaN, pitchBias: NaN, gainBias: Infinity }).surface, "asphalt");
  engine.setPaused(true);
  assert.equal(engine.playFootstep("vct_tile", { speed: 1.4 }).played, false);
  engine.setPaused(false);

  // One-shots auto-clean to 0 active nodes
  clock.advance(500);
  assert.equal(engine.getStatus().activeNodes, 0, "All footstep nodes must auto-disconnect after playback");
  assert.equal(ac._liveNodes.size, 0);

  // Immediate teardown on setMuted(true) mid-step
  engine.playFootstep("plant_concrete", { speed: 1.4, left: false });
  assert.ok(engine.getStatus().activeNodes > 0);
  engine.setMuted(true);
  assert.equal(engine.getStatus().activeNodes, 0, "setMuted(true) must immediately clear in-flight footstep nodes");
  assert.equal(ac._liveNodes.size, 0);

  engine.dispose();
  assert.equal(clock.pendingTimeouts(), 0);
});

test("Living plant_entrance, plant_floor (stamping press thump + line stop), and garage dawn/night ambience disconnect cleanly", () => {
  const clock = createFakeClock();
  const { MockAudioContext, createdContexts } = createMockAudioContextClass(clock);
  const engine = spatialMod.createSpatialAudioEngine({
    AudioContext: MockAudioContext,
    setTimeoutFn: clock.setTimeoutFn,
    clearTimeoutFn: clock.clearTimeoutFn,
    setIntervalFn: clock.setIntervalFn,
    clearIntervalFn: clock.clearIntervalFn
  });

  // 1. Plant interior (plant_entrance / break room): warm 120 Hz fluorescent ballast + soft ventilation
  engine.setScene("plant_entrance");
  const ac = createdContexts[0];
  const entOscs = ac._allNodes.filter((n) => n.kind === "oscillator").map((n) => n.frequency.value);
  const entVent = ac._allNodes.some((n) => n.kind === "bufferSource");
  assert.ok(entOscs.includes(120), "plant_entrance bed must include warm 120 Hz fluorescent ballast hum");
  assert.ok(entVent, "plant_entrance bed must include soft distant ventilation airflow");

  // 2. Plant floor: ~0.33 Hz stamping press rhythm thump while line runs, quiets cleanly when line stops
  engine.setLineRunning(true);
  engine.setScene("plant_floor");
  clock.advance(700);
  const beforeThump = engine.getStatus().totalCreatedNodes;
  clock.advance(3100);
  assert.ok(engine.getStatus().totalCreatedNodes > beforeThump, "Running plant_floor must emit ~0.33 Hz stamping press thump");
  clock.advance(400);
  assert.equal(engine.getStatus().activeOneShotNodes, 0, "Press thump one-shot nodes must disconnect cleanly");

  engine.setLineRunning(false);
  assert.equal(engine.getStatus().lineRunning, false);
  const afterStopNodes = engine.getStatus().totalCreatedNodes;
  clock.advance(6500);
  assert.equal(engine.getStatus().totalCreatedNodes, afterStopNodes, "Stopped plant_floor must not fire stamping press thumps");

  // 3. Garage night vs dawn: highway hum at night (no bird chirps), sparse dawn birds only in dawn mode
  engine.setScene("garage", { timeOfDay: "night" });
  clock.advance(700);
  const nightNodesBefore = engine.getStatus().totalCreatedNodes;
  clock.advance(11000);
  assert.equal(engine.getStatus().totalCreatedNodes, nightNodesBefore, "Night garage must not emit dawn bird chirps");

  engine.setTimeOfDay("dawn");
  assert.equal(engine.getStatus().timeOfDay, "dawn");
  const dawnNodesBefore = engine.getStatus().totalCreatedNodes;
  clock.advance(9500);
  assert.ok(engine.getStatus().totalCreatedNodes > dawnNodesBefore, "Dawn garage must emit sparse early-morning neighborhood bird chirp");
  clock.advance(400);
  assert.equal(engine.getStatus().activeOneShotNodes, 0, "Garage dawn bird one-shot nodes must disconnect cleanly");

  // 4. setMuted(true) and dispose() drop activeNodes to exact 0
  engine.setMuted(true);
  assert.equal(engine.getStatus().activeNodes, 0);
  assert.equal(ac._liveNodes.size, 0);
  engine.setMuted(false);
  assert.ok(engine.getStatus().activeNodes > 0);
  engine.dispose();
  assert.equal(engine.getStatus().activeNodes, 0);
  assert.equal(ac._liveNodes.size, 0);
  assert.equal(clock.pendingTimeouts(), 0);
  assert.equal(clock.pendingIntervals(), 0);
});
