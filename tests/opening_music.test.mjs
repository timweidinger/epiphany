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
    for (let guard = 0; guard < 10000; guard++) {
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

function createMockDoc() {
  const listeners = new Map();
  return {
    addEventListener(type, fn, capture) {
      if (!listeners.has(type)) listeners.set(type, new Set());
      listeners.get(type).add({ fn, capture: !!capture });
    },
    removeEventListener(type, fn, capture) {
      const set = listeners.get(type);
      if (!set) return;
      for (const entry of set) {
        if (entry.fn === fn && entry.capture === !!capture) set.delete(entry);
      }
    },
    dispatch(type) {
      const set = listeners.get(type);
      if (!set) return;
      for (const entry of Array.from(set)) entry.fn({ type });
    },
    listenerCount() {
      let n = 0;
      for (const set of listeners.values()) n += set.size;
      return n;
    }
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
      this.suspendCalls = 0;
      createdContexts.push(this);
    }
    get currentTime() {
      return clock.nowSec();
    }
    resume() {
      this.resumeCalls += 1;
      if (opts.rejectResume) return Promise.reject(new Error("Autoplay suspended"));
      this.state = "running";
      return Promise.resolve();
    }
    suspend() {
      this.suspendCalls += 1;
      this.state = "suspended";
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
    createDelay(maxDelay = 1.0) {
      const n = new MockNode("delay", this);
      n.maxDelay = maxDelay;
      n.delayTime = new MockAudioParam("delayTime", 0);
      return n;
    }
    createBuffer(channels, length, sampleRate) {
      const data = new Float32Array(length);
      return { numberOfChannels: channels, length, sampleRate, getChannelData: () => data };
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

test("Opening score starts cleanly on title load, progresses across bars, and releases expired note nodes", () => {
  const clock = createFakeClock();
  const { MockAudioContext, createdContexts } = createMockAudioContextClass(clock);
  const engine = spatialMod.createSpatialAudioEngine({
    AudioContext: MockAudioContext,
    setTimeoutFn: clock.setTimeoutFn,
    clearTimeoutFn: clock.clearTimeoutFn,
    setIntervalFn: clock.setIntervalFn,
    clearIntervalFn: clock.clearIntervalFn
  });

  const st0 = engine.startOpeningMusic({ fadeInSec: 1.5 });
  assert.equal(st0.openingMusicActive, true);
  assert.equal(st0.openingMusicPending, false);
  assert.ok(st0.openingMusicGain > 0.5, "Title opening score must be audible");
  assert.ok(st0.activeOpeningMusicNodes > 10, "Opening score must create layered pad, bass, echo, and Rhodes nodes");
  assert.equal(st0.activeNodes, createdContexts[0]._liveNodes.size);

  // Verify 1.5 s smooth fade-in ramp was scheduled
  const ac = createdContexts[0];
  const fadeGain = ac._allNodes.find((n) => n.kind === "gain" && n.gain.ops.some((op) => op.op === "lin" && Math.abs(op.time - 1.5) < 0.01));
  assert.ok(fadeGain, "Opening score must schedule 1.5 s linear fade-in");

  // Verify D minor bass fundamental (73.42 Hz) and Rhodes tones are present
  const oscFreqs = ac._allNodes.filter((n) => n.kind === "oscillator").map((n) => n.frequency.value);
  assert.ok(oscFreqs.some((f) => Math.abs(f - 73.42) < 0.1), "Opening score must include D2 (73.42 Hz) cello/sub-bass root");

  // Advance across two full 8-bar cycles (~60 s) and verify bounded live nodes with zero leaks
  clock.advance(60000);
  const stAfter = engine.getStatus();
  assert.equal(stAfter.openingMusicActive, true);
  assert.equal(stAfter.activeNodes, ac._liveNodes.size, "Tracked activeNodes must exactly match live AudioNodes");
  assert.ok(stAfter.activeNodes < 140, `Live nodes must stay bounded over 60 s (got ${stAfter.activeNodes})`);
  assert.ok(stAfter.totalDisconnectedNodes > 100, "Expired chord and pluck voices must auto-disconnect");

  engine.dispose();
  assert.equal(engine.getStatus().activeNodes, 0);
  assert.equal(ac._liveNodes.size, 0);
  assert.equal(clock.pendingTimeouts(), 0);
  assert.equal(clock.pendingIntervals(), 0);
});

test("Blocked autoplay arms one-time gesture unlock (pointerdown/keydown/click) and fades in smoothly over 1.5 s", () => {
  const clock = createFakeClock();
  const doc = createMockDoc();
  let activated = false;
  const { MockAudioContext, createdContexts } = createMockAudioContextClass(clock, { initialState: "suspended" });
  const engine = spatialMod.createSpatialAudioEngine({
    AudioContext: MockAudioContext,
    allowBeforeGesture: false,
    hasUserGesture: () => activated,
    documentTarget: doc,
    setTimeoutFn: clock.setTimeoutFn,
    clearTimeoutFn: clock.clearTimeoutFn,
    setIntervalFn: clock.setIntervalFn,
    clearIntervalFn: clock.clearIntervalFn
  });

  // Attempt startup on title load while autoplay is blocked
  const stBlocked = engine.startOpeningMusic({ fadeInSec: 1.5 });
  assert.equal(stBlocked.openingMusicActive, false, "Must wait for gesture when AudioContext starts suspended");
  assert.equal(stBlocked.openingMusicPending, true, "Must report openingMusicPending while waiting to unlock");
  assert.equal(createdContexts[0].resumeCalls, 0, "Must not call resume() before gesture to avoid console warnings");
  assert.equal(doc.listenerCount(), 3, "Must register pointerdown, keydown, and click unlock listeners");

  // First user interaction unlocks AudioContext, removes listeners, and fades opening music in
  activated = true;
  doc.dispatch("pointerdown");
  assert.equal(doc.listenerCount(), 0, "Unlock listener must be strictly one-time");
  assert.equal(createdContexts[0].resumeCalls, 1, "Unlock must resume suspended AudioContext");

  const stUnlocked = engine.getStatus();
  assert.equal(stUnlocked.openingMusicActive, true);
  assert.equal(stUnlocked.openingMusicPending, false);
  assert.ok(stUnlocked.activeNodes > 0);
  assert.equal(stUnlocked.eventCounts.openingStarts, 1);

  // Calling startOpeningMusic again (e.g. clicking Clock In) must not restart or double voices
  engine.startOpeningMusic({ fadeInSec: 1.5 });
  assert.equal(engine.getStatus().eventCounts.openingStarts, 1);
  assert.equal(clock.pendingIntervals(), 1);

  engine.dispose();
  assert.equal(engine.getStatus().activeNodes, 0);
  assert.equal(createdContexts[0]._liveNodes.size, 0);
});

test("Voice ducking drops opening music ~-7 dB smoothly and restores cleanly after voice ends", () => {
  const clock = createFakeClock();
  const { MockAudioContext, createdContexts } = createMockAudioContextClass(clock);
  const engine = spatialMod.createSpatialAudioEngine({
    AudioContext: MockAudioContext,
    setTimeoutFn: clock.setTimeoutFn,
    clearTimeoutFn: clock.clearTimeoutFn,
    setIntervalFn: clock.setIntervalFn,
    clearIntervalFn: clock.clearIntervalFn
  });

  engine.startOpeningMusic({ fadeInSec: 1.5 });
  const normalGain = engine.getStatus().openingMusicGain;
  assert.equal(engine.getStatus().openingMusicDucked, false);

  engine.setOpeningMusicDucked(true);
  const duckedStatus = engine.getStatus();
  assert.equal(duckedStatus.openingMusicDucked, true);
  const ratio = duckedStatus.openingMusicGain / normalGain;
  const dbDrop = 20 * Math.log10(ratio);
  assert.ok(dbDrop <= -6.5 && dbDrop >= -7.5, `Voice ducking must be ~-7 dB (got ${dbDrop.toFixed(2)} dB)`);

  // Verify setTargetAtTime duck curve was scheduled
  const ac = createdContexts[0];
  const duckNode = ac._allNodes.find((n) => n.kind === "gain" && n.gain.ops.some((op) => op.op === "target" && Math.abs(op.val - 0.4467) < 0.01));
  assert.ok(duckNode, "Ducking must smoothly ramp duckGain via setTargetAtTime");

  // Restore after voice ends
  engine.setOpeningMusicDucked(false);
  assert.equal(engine.getStatus().openingMusicDucked, false);
  assert.equal(engine.getStatus().openingMusicGain, normalGain);

  engine.dispose();
  assert.equal(engine.getStatus().activeNodes, 0);
});

test("Graceful 4 s fade-out on entering plant interior disconnects every node and cancels timers", () => {
  const clock = createFakeClock();
  const { MockAudioContext, createdContexts } = createMockAudioContextClass(clock);
  const engine = spatialMod.createSpatialAudioEngine({
    AudioContext: MockAudioContext,
    setTimeoutFn: clock.setTimeoutFn,
    clearTimeoutFn: clock.clearTimeoutFn,
    setIntervalFn: clock.setIntervalFn,
    clearIntervalFn: clock.clearIntervalFn
  });

  engine.startOpeningMusic({ fadeInSec: 1.5 });
  clock.advance(2000);
  const beforeFadeNodes = engine.getStatus().activeNodes;
  assert.ok(beforeFadeNodes > 0);

  engine.stopOpeningMusic(4.0);
  const midFade = engine.getStatus();
  assert.equal(midFade.openingMusicFadingOut, true);
  assert.equal(midFade.openingMusicActive, true);

  // Confirm 4.0 s smooth fade-out to 1e-4 was scheduled
  const ac = createdContexts[0];
  const fadeOutGain = ac._allNodes.find((n) => n.kind === "gain" && n.gain.ops.some((op) => op.op === "exp" && op.val <= 0.001 && Math.abs(op.time - 6.0) < 0.05));
  assert.ok(fadeOutGain, "stopOpeningMusic(4.0) must schedule a 4.0 s smooth fade-out to silence");

  // Advance past 4.0 s fade-out -> every opening music node must be disconnected
  clock.advance(4200);
  const afterFade = engine.getStatus();
  assert.equal(afterFade.openingMusicActive, false);
  assert.equal(afterFade.openingMusicFadingOut, false);
  assert.equal(afterFade.activeOpeningMusicNodes, 0);
  assert.equal(afterFade.activeNodes, 0);
  assert.equal(ac._liveNodes.size, 0);
  assert.equal(clock.pendingIntervals(), 0);
  assert.equal(clock.pendingTimeouts(), 0);
});

test("Pause/resume suspends cleanly without doubled voices, and setMuted(true) drops activeNodes to 0", () => {
  const clock = createFakeClock();
  const { MockAudioContext, createdContexts } = createMockAudioContextClass(clock);
  const engine = spatialMod.createSpatialAudioEngine({
    AudioContext: MockAudioContext,
    setTimeoutFn: clock.setTimeoutFn,
    clearTimeoutFn: clock.clearTimeoutFn,
    setIntervalFn: clock.setIntervalFn,
    clearIntervalFn: clock.clearIntervalFn
  });

  engine.startOpeningMusic({ fadeInSec: 1.5 });
  const ac = createdContexts[0];
  clock.advance(1000);

  // Pause: suspend AudioContext and ensure scheduler spawns zero new oscillators while paused
  engine.setPaused(true);
  assert.equal(ac.suspendCalls, 1);
  const createdBeforePause = engine.getStatus().totalCreatedNodes;
  clock.advance(5000);
  assert.equal(engine.getStatus().totalCreatedNodes, createdBeforePause, "Paused opening music must not spawn new oscillators");
  assert.equal(clock.pendingIntervals(), 1, "Paused opening music must keep a single scheduler handle");

  // Resume: single instance resumes cleanly without doubled voices
  engine.setPaused(false);
  assert.equal(ac.resumeCalls, 1);
  assert.equal(engine.getStatus().eventCounts.openingStarts, 1, "Resuming from pause must not double-start opening music");
  assert.equal(clock.pendingIntervals(), 1, "Resuming from pause must not leak duplicate intervals");
  clock.advance(2000);
  assert.ok(engine.getStatus().totalCreatedNodes > createdBeforePause, "Resumed opening music must resume scheduling notes");

  // Mute: immediately silences and drops activeNodes to exact 0
  engine.setMuted(true);
  const stMuted = engine.getStatus();
  assert.equal(stMuted.muted, true);
  assert.equal(stMuted.openingMusicActive, false);
  assert.equal(stMuted.openingMusicGain, 0);
  assert.equal(stMuted.activeOpeningMusicNodes, 0);
  assert.equal(stMuted.activeNodes, 0, "setMuted(true) must drop activeNodes to exact 0");
  assert.equal(ac._liveNodes.size, 0, "MockAudioContext must have 0 live nodes after setMuted(true)");

  // Unmute while still on title/lot restores opening music cleanly
  engine.setMuted(false);
  assert.equal(engine.getStatus().openingMusicActive, true);
  assert.ok(engine.getStatus().activeNodes > 0);

  // Stop opening music, then mute/unmute -> must NOT resurrect stopped opening music
  engine.stopOpeningMusic({ immediate: true });
  assert.equal(engine.getStatus().activeNodes, 0);
  engine.setMuted(true);
  engine.setMuted(false);
  assert.equal(engine.getStatus().openingMusicActive, false);
  assert.equal(engine.getStatus().activeNodes, 0);

  engine.dispose();
  assert.equal(clock.pendingTimeouts(), 0);
  assert.equal(clock.pendingIntervals(), 0);
});

test("game.html wires title opening score, voice ducking, plant interior 4 s fade-out, and AudioMgr.getStats telemetry", () => {
  const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const audioJs = fs.readFileSync(path.join(ROOT, "audio_spatial.js"), "utf8");

  assert.ok(gameHtml.includes("AudioMgr.startOpeningMusic({ fadeInSec: 1.5 })"), "game.html must start opening music on title load and prologue entry");
  assert.ok(gameHtml.includes('if (id !== "plant_lot") AudioMgr.stopOpeningMusic(4.0)'), "game.html must fade out opening music over 4 s when entering plant interior");
  assert.ok(gameHtml.includes("SPATIAL_AUDIO.setOpeningMusicDucked"), "game.html AudioMgr must duck opening music during narration/thoughts");
  assert.ok(gameHtml.includes("openingMusicActive"), "AudioMgr.getStats() must expose openingMusicActive");
  assert.ok(gameHtml.includes("openingMusicGain"), "AudioMgr.getStats() must expose openingMusicGain");
  assert.ok(gameHtml.includes("activeNodes:"), "AudioMgr.getStats() must expose combined activeNodes");

  // Strict hygiene on both files
  assert.equal(audioJs.includes("\u2014"), false, "audio_spatial.js must contain zero em dashes");
  assert.equal(gameHtml.includes("\u2014"), false, "game.html must contain zero em dashes");
});
