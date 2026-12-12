/* Epiphany: Tactile Spatial Audio & Scene-Aware Ambient Soundscape Engine
 * Pure procedural WebAudio synthesis (zero MP3 bloat, zero narration/speech).
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.EPIPHANY_AUDIO_SPATIAL = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

const SCENE_NAMES = ["garage", "depot_lot", "boardroom", "factory", "plant_lot", "plant_entrance", "plant_floor", "muted"];
const CROSSFADE_MS = 600, CROSSFADE_SEC = 0.6;
const MATS = ["aluminum", "brass", "elastomer", "steel"];
const PART_MATERIAL_MAP = {};
"01111233332333203331".split("").forEach((c, i) => { PART_MATERIAL_MAP[i + 1] = MATS[+c]; });

// Presets: t=[w(s=sine,t=tri),f0,f1,dur,gain,delay,atk], n=[dur,gain,ft(bp/hp/lp),ff,ff1,q,pink,delay,atk]
const W = { s: "sine", t: "triangle", bp: "bandpass", hp: "highpass", lp: "lowpass" };
const SEAT = {
  elastomer: { t: [["s", 162, 68, 0.095, 0.095, 0, 0.005]], n: [[0.055, 0.036, "bp", 380, 210, 1.3, 1, 0, 0.006]] },
  brass: { t: [["t", 980, 955, 0.105, 0.068, 0, 0.002], ["s", 1470, 1450, 0.095, 0.052, 0, 0.002], ["s", 2210, 2160, 0.055, 0.026, 0, 0.002], ["s", 210, 115, 0.048, 0.045, 0.012, 0.003]] },
  steel: { n: [[0.015, 0.058, "hp", 2800, 0, 1.2, 0, 0, 0.001]], t: [["t", 2340, 2260, 0.068, 0.064, 0, 0.001], ["s", 3920, 3820, 0.048, 0.038, 0, 0.001], ["s", 260, 120, 0.04, 0.042, 0, 0.002]] },
  aluminum: { n: [[0.016, 0.052, "bp", 2600, 0, 1.6, 0, 0, 0.001]], t: [["t", 1620, 1580, 0.088, 0.072, 0, 0.0015], ["s", 2890, 2810, 0.064, 0.044, 0, 0.0015], ["s", 175, 82, 0.065, 0.062, 0.016, 0.004]] }
};
const TORQUE = {
  // Click 1 (spring break-over snap + 3.4 kHz pawl ring) + Click 2 (+28ms anvil double-click)
  spec: {
    n: [[0.018, 0.085, "hp", 2200, 0, 1.1, 0, 0, 0.001], [0.014, 0.065, "bp", 2900, 0, 1.8, 0, 0.028, 0.001]],
    t: [["t", 2450, 940, 0.026, 0.095, 0, 0.001], ["s", 3400, 3340, 0.072, 0.08, 0, 0.001], ["s", 5100, 4980, 0.042, 0.032, 0, 0.001], ["t", 1880, 760, 0.022, 0.078, 0.028, 0.001], ["s", 3420, 3360, 0.044, 0.052, 0.028, 0.001]]
  },
  miss: { n: [[0.016, 0.055, "bp", 1650, 0, 2.2, 0, 0, 0.001]], t: [["t", 1480, 690, 0.028, 0.065, 0, 0.001]] }
};
const BOARDROOM = {
  coffee_clink: { pan: 0.18, t: [["s", 3120, 3090, 0.088, 0.034, 0, 0.001], ["s", 4780, 4730, 0.062, 0.02, 0, 0.001]] },
  pen_click: { pan: -0.14, n: [[0.01, 0.038, "hp", 2600, 0, 1.2, 0, 0, 0.001]], t: [["t", 2950, 1750, 0.014, 0.036, 0, 0.001], ["t", 3680, 2150, 0.016, 0.032, 0.024, 0.001]] }
};

// Surface-aware leather work-boot profiles: heel thump + sole crunch/tap + room slap reflection.
const FOOTSTEP_SURFACES = ["asphalt", "vct_tile", "plant_concrete", "garage_concrete"];
const SPACE_SURFACE = { plant_lot: "asphalt", plant_entrance: "vct_tile", plant_floor: "plant_concrete", garage: "garage_concrete" };
const FOOTSTEPS = {
  asphalt: {
    t: [["s", 95, 48, 0.068, 0.098, 0, 0.003]],
    n: [[0.048, 0.066, "hp", 2750, 1750, 0.9, 0, 0.002, 0.002], [0.056, 0.072, "bp", 760, 430, 1.0, 1, 0.004, 0.003]]
  },
  vct_tile: {
    t: [["s", 142, 76, 0.05, 0.076, 0, 0.002], ["t", 560, 420, 0.024, 0.048, 0, 0.0015]],
    n: [[0.034, 0.088, "bp", 620, 460, 2.4, 1, 0, 0.0015], [0.045, 0.03, "bp", 1650, 1050, 1.3, 1, 0.016, 0.006], [0.048, 0.022, "bp", 920, 640, 1.4, 1, 0.038, 0.004]]
  },
  plant_concrete: {
    t: [["s", 110, 52, 0.082, 0.114, 0, 0.0035]],
    n: [[0.062, 0.086, "bp", 390, 225, 0.9, 1, 0.002, 0.003], [0.076, 0.04, "bp", 2050, 1250, 1.1, 1, 0.02, 0.01], [0.072, 0.019, "bp", 680, 410, 1.1, 1, 0.065, 0.006]]
  },
  garage_concrete: {
    t: [["s", 138, 64, 0.072, 0.098, 0, 0.0035]],
    n: [[0.058, 0.084, "bp", 440, 265, 0.85, 1, 0, 0.003], [0.082, 0.042, "bp", 2150, 1320, 0.95, 1, 0.018, 0.01]]
  }
};

// Friday 5:41 AM Michigan stamping-plant opening score (66 BPM, D minor):
// Warm Rhodes/Wurlitzer chords, detuned analog dawn pad, deep cello/sub-bass root, and sparse plucked guitar.
const SCORE_BEAT_SEC = 60 / 66;
const SCORE_BEAT_MS = Math.round(SCORE_BEAT_SEC * 1000);
const SCORE_TARGET_GAIN = 0.78;
const SCORE_DUCK_GAIN = 0.4467; // -7.0 dB under voice narration
const SCORE_BARS = [
  { b: 73.42, p: [146.83, 220], c: [174.61, 220, 261.63, 329.63], a: [[1.5, 440, 0.92], [3, 349.23, 0.82], [3.5, 329.63, 0.72]], b2: [[1, 523.25, 0.8], [2.5, 440, 0.86], [3.5, 349.23, 0.74]] },
  { b: 58.27, p: [116.54, 174.61], c: [174.61, 220, 261.63, 293.66], a: [[1, 293.66, 0.84], [2.5, 440, 0.76]], b2: [[1.5, 329.63, 0.78], [2, 293.66, 0.85], [3.5, 440, 0.7]] },
  { b: 98, p: [146.83, 196], c: [174.61, 220, 233.08, 293.66], a: [[1.5, 392, 0.86], [3, 349.23, 0.8], [3.5, 293.66, 0.76]], b2: [[1, 466.16, 0.78], [2.5, 440, 0.82], [3.5, 392, 0.74]] },
  { b: 110, p: [164.81, 220], c: [164.81, 196, 220, 293.66], a: [[2, 277.18, 0.84], [3, 329.63, 0.72]], b2: [[1.5, 329.63, 0.8], [2.5, 277.18, 0.84], [3.5, 220, 0.68]] },
  { b: 87.31, p: [130.81, 174.61], c: [174.61, 220, 261.63, 329.63], a: [[1.5, 329.63, 0.82], [2.5, 349.23, 0.86], [3.5, 440, 0.78]], b2: [[1, 523.25, 0.76], [2, 440, 0.84], [3, 329.63, 0.74]] },
  { b: 82.41, p: [130.81, 196], c: [164.81, 196, 261.63, 329.63], a: [[1, 392, 0.82], [2.5, 329.63, 0.76]], b2: [[1.5, 392, 0.84], [3, 329.63, 0.78], [3.5, 293.66, 0.72]] },
  { b: 98, p: [146.83, 196], c: [174.61, 220, 233.08, 293.66], a: [[1.5, 293.66, 0.82], [3, 349.23, 0.8], [3.5, 329.63, 0.7]], b2: [[1, 349.23, 0.8], [2, 293.66, 0.82], [3.5, 261.63, 0.72]] },
  { b: 73.42, p: [146.83, 220], c: [146.83, 220, 261.63, 329.63], a: [[2, 293.66, 0.78]], b2: [[1.5, 293.66, 0.78], [3, 440, 0.62]] }
];

const clamp = (v, lo, hi) => { const n = +v; return !Number.isFinite(n) ? lo : n < lo ? lo : n > hi ? hi : n; };
const sFreq = (f, fb) => clamp(Number.isFinite(f) ? f : (fb || 440), 20, 20000);
const sGain = (g, fb) => clamp(Number.isFinite(g) ? g : (fb || 1e-4), 1e-4, 1);
const sTime = (t) => Math.max(0, Number.isFinite(t) ? t : 0);
const normScene = (n) => (n === "pitch_room" ? "boardroom" : SCENE_NAMES.includes(n) ? n : "muted");
const normTod = (t) => (t === "dawn" || t === "morning" ? "dawn" : "night");
const normSurface = (s) => (typeof s === "string" && (FOOTSTEPS[s] ? s : SPACE_SURFACE[s])) || "garage_concrete";

function classifyPartMaterial(x) {
  if (typeof x === "string") {
    const s = x.toLowerCase();
    if (SEAT[s]) return s;
    if (/epdm|elastomer|o-ring|rubber|boot/.test(s)) return "elastomer";
    if (/brass|bronze|c26000|c36000/.test(s)) return "brass";
    if (/6061|aluminum|billet/.test(s)) return "aluminum";
    if (/steel|stainless|17-4ph|a4-80/.test(s)) return "steel";
    return "aluminum";
  }
  if (typeof x === "number" && PART_MATERIAL_MAP[x]) return PART_MATERIAL_MAP[x];
  if (x && typeof x === "object") {
    if (PART_MATERIAL_MAP[x.idx]) return PART_MATERIAL_MAP[x.idx];
    if (x.sfx === "sfx_oring_seat") return "elastomer";
    if (x.sfx === "sfx_brass_thread") return "brass";
    return classifyPartMaterial(x.material || x.name || "");
  }
  return "aluminum";
}

function createSpatialAudioEngine(options) {
  const o = options || {}, customAC = o.AudioContext || null;
  const allowEarly = o.allowBeforeGesture !== undefined ? !!o.allowBeforeGesture : !!customAC;
  const docTarget = o.documentTarget || (typeof document !== "undefined" ? document : null);
  const setT = o.setTimeoutFn || setTimeout, clrT = o.clearTimeoutFn || clearTimeout;
  const setI = o.setIntervalFn || setInterval, clrI = o.clearIntervalFn || clearInterval;
  let ctx = null, wBuf = null, pBuf = null, muted = false, paused = false, scene = "muted", disposed = false, hooked = false;
  let activeBed = null, dynoBed = null, openingMusic = null, lastDynoT = 22, dynoRelief = false, created = 0, disconn = 0;
  let lineRunning = true, garageTod = "night", lastFootstepSurface = null;
  let openingWanted = false, openingFadeInSec = 1.5, openingBaseGain = 1.0, openingDucked = false, openingResuming = false;
  const fading = [], events = [], nodes = new Set(), shots = new Set(), musicShots = new Set(), timers = new Set(), ints = new Set();
  const counts = { handFoley: 0, torqueClick: 0, partSeat: 0, caliperSlide: 0, dynoValve: 0, boardroomCue: 0, footstep: 0, sceneChanges: 0, openingStarts: 0 };
  const dyno = { running: false, tempC: 22, strokeMm: 0, completed: false };
  const fac = { stage: 2, runningCncCount: 1, activeWashCount: 0, activeAssemblyCount: 1, conveyorCount: 4, cameraDistance: 16 };

  const logEvt = (k, d) => { events.push({ kind: k, detail: d || null }); if (events.length > 48) events.shift(); };
  const hasGesture = () => {
    if (allowEarly) return true;
    if (o.hasUserGesture) return !!o.hasUserGesture();
    return typeof navigator === "undefined" || !navigator.userActivation || !!navigator.userActivation.hasBeenActive;
  };
  const addT = (fn, ms) => { const h = setT(() => { timers.delete(h); fn(); }, ms); timers.add(h); return h; };
  const dropT = (h) => { if (h != null && timers.has(h)) { timers.delete(h); clrT(h); } };
  const addI = (fn, ms) => { const h = setI(fn, ms); ints.add(h); return h; };
  const dropI = (h) => { if (h != null && ints.has(h)) { ints.delete(h); clrI(h); } };
  const track = (n) => { if (n && !nodes.has(n)) { nodes.add(n); created += 1; } return n; };
  const release = (n) => { if (!n) return; try { n.disconnect?.(); } catch (_) {} if (nodes.has(n)) { nodes.delete(n); disconn += 1; } };
  const stopSrc = (s) => { if (!s) return; try { s.onended = null; } catch (_) {} try { s.stop?.(); } catch (_) {} };
  let unhookGesture = null;

  function hookGesture() {
    if (hooked || !docTarget || !docTarget.addEventListener) return;
    hooked = true;
    const evts = ["pointerdown", "keydown", "click"];
    const unlock = () => {
      evts.forEach((e) => docTarget.removeEventListener(e, unlock, true));
      hooked = false;
      unhookGesture = null;
      if (disposed) return;
      if (ctx && ctx.state === "suspended" && ctx.resume && !paused && !muted) {
        try { ctx.resume()?.catch?.(() => {}); } catch (_) {}
      }
      if (!muted && !paused && scene !== "muted" && !activeBed) startBed(scene);
      if (!muted && !paused && dyno.running && scene === "garage" && !dynoBed) ensureDynoBed();
      if (!muted && !paused && openingWanted && !openingMusic) launchOpeningMusic(true);
    };
    unhookGesture = () => {
      evts.forEach((e) => docTarget.removeEventListener(e, unlock, true));
      hooked = false;
      unhookGesture = null;
    };
    evts.forEach((e) => docTarget.addEventListener(e, unlock, true));
  }

  function createCtxIfNeeded() {
    if (ctx) return ctx;
    const AC = customAC || (typeof window !== "undefined" && (window.AudioContext || window.webkitAudioContext)) || null;
    if (!AC) return null;
    try { ctx = new AC(); } catch (_) { return null; }
    return ctx;
  }

  function ensureCtx() {
    if (disposed || muted) return null;
    if (!ctx) {
      if (!hasGesture()) { hookGesture(); return null; }
      if (!createCtxIfNeeded()) return null;
    }
    if (ctx?.state === "suspended" && ctx.resume && hasGesture() && !paused) { try { ctx.resume()?.catch?.(() => {}); } catch (_) {} }
    return ctx;
  }

  function noiseBuf(ac, pink) {
    if (!ac?.createBuffer) return null;
    if (pink ? pBuf : wBuf) return pink ? pBuf : wBuf;
    const sr = Math.max(8000, +ac.sampleRate || 44100), len = Math.min(sr * 2, 96000);
    const buf = ac.createBuffer(1, len, sr), ch = buf?.getChannelData?.(0);
    if (ch) {
      let s = pink ? 918273645 : 135792468, b0 = 0, b1 = 0, b2 = 0;
      for (let i = 0; i < len; i++) {
        s = (s * 1664525 + 1013904223) >>> 0;
        const w = (s / 4294967296) * 2 - 1;
        if (pink) { b0 = 0.99765 * b0 + w * 0.099046; b1 = 0.963 * b1 + w * 0.2965164; b2 = 0.57 * b2 + w * 1.0526913; ch[i] = clamp((b0 + b1 + b2 + w * 0.1848) * 0.16, -1, 1); }
        else ch[i] = w;
      }
    }
    if (pink) pBuf = buf; else wBuf = buf;
    return buf;
  }

  function outChain(ac, pan) {
    if (Number.isFinite(pan) && Math.abs(pan) > 0.001 && ac.createStereoPanner) {
      const p = track(ac.createStereoPanner());
      p.pan?.setValueAtTime?.(clamp(pan, -1, 1), sTime(ac.currentTime));
      p.connect(ac.destination);
      return { dest: p, list: [p] };
    }
    return { dest: ac.destination, list: [] };
  }

  function envGain(ac, gain, t0, atk, dur, dest) {
    const g = track(ac.createGain());
    g.gain.setValueAtTime(1e-4, t0);
    g.gain.linearRampToValueAtTime(sGain(gain, 0.04), t0 + atk);
    g.gain.exponentialRampToValueAtTime(1e-4, t0 + dur);
    g.connect(dest);
    return g;
  }

  function regShot(src, list, ms) {
    const shot = { src, nodes: list, cleaned: false, timer: null, cleanup: null };
    shot.cleanup = () => {
      if (shot.cleaned) return;
      shot.cleaned = true; dropT(shot.timer); shot.timer = null;
      stopSrc(shot.src); shot.nodes.forEach(release); shots.delete(shot);
    };
    shots.add(shot);
    shot.timer = addT(shot.cleanup, Math.max(40, Math.ceil(ms)));
    src.onended = shot.cleanup;
  }

  function tone(ac, type, f0, f1, dur, gain, delay, atk, pan) {
    const t0 = sTime(ac.currentTime) + sTime(delay || 0), d = clamp(dur || 0.06, 0.008, 2.5), a = clamp(atk || 0.002, 0.001, d * 0.5);
    const a0 = sFreq(f0, 1000), a1 = f1 ? sFreq(f1, a0) : a0;
    const osc = track(ac.createOscillator()), out = outChain(ac, pan), g = envGain(ac, gain || 0.05, t0, a, d, out.dest);
    osc.type = type || "sine"; osc.frequency.setValueAtTime(a0, t0);
    if (Math.abs(a1 - a0) > 0.5) osc.frequency.exponentialRampToValueAtTime(a1, t0 + d);
    osc.connect(g); regShot(osc, [osc, g, ...out.list], ((delay || 0) + d + 0.06) * 1000);
    osc.start(t0); osc.stop(t0 + d + 0.015);
  }

  function noise(ac, dur, gain, ft, ff, ff1, q, pink, delay, atk, pan) {
    const buf = noiseBuf(ac, !!pink); if (!buf) return;
    const t0 = sTime(ac.currentTime) + sTime(delay || 0), d = clamp(dur || 0.05, 0.008, 2.5), a = clamp(atk || 0.003, 0.001, d * 0.5);
    const src = track(ac.createBufferSource()), out = outChain(ac, pan), g = envGain(ac, gain || 0.04, t0, a, d, out.dest);
    src.buffer = buf; src.loop = true;
    const list = [src, g, ...out.list]; let head = src;
    if (ac.createBiquadFilter) {
      const flt = track(ac.createBiquadFilter()), c0 = sFreq(ff || 2200, 2200);
      flt.type = ft || "bandpass"; flt.frequency.setValueAtTime(c0, t0);
      if (ff1) flt.frequency.exponentialRampToValueAtTime(sFreq(ff1, c0), t0 + d);
      flt.Q?.setValueAtTime?.(clamp(q || 1.4, 0.2, 18), t0);
      head.connect(flt); head = flt; list.push(flt);
    }
    head.connect(g); regShot(src, list, ((delay || 0) + d + 0.06) * 1000);
    // Each shot reads the looped noise from a random point, so repeated sounds are never the same sample.
    // The attack comes from the gain envelope, not the buffer, so no shot depends on the buffer's start.
    src.start(t0, Number.isFinite(buf.duration) ? Math.random() * buf.duration : 0); src.stop(t0 + d + 0.015);
  }

  function playProfile(ac, prof, pan) {
    const p = Number.isFinite(pan) ? pan : (prof.pan || 0);
    (prof.n || []).forEach((v) => noise(ac, v[0], v[1], W[v[2]] || v[2], v[3], v[4], v[5], v[6], v[7], v[8], p));
    (prof.t || []).forEach((v) => tone(ac, W[v[0]] || v[0], v[1], v[2], v[3], v[4], v[5], v[6], p));
  }

  const startFoley = (k, d) => { const ac = ensureCtx(); if (!ac) return null; counts[k] += 1; logEvt(k, d); return ac; };
  const missRes = (ex) => Object.assign({ played: false, reason: muted ? "muted" : "no_context" }, ex);

  function playTorqueClick(cfg) {
    const c = cfg || {}, inSpec = c.inSpec !== false, ac = startFoley("torqueClick", { inSpec, torqueNm: c.torqueNm || 12 });
    if (!ac) return missRes({ inSpec, peakFreqHz: 3400 });
    playProfile(ac, inSpec ? TORQUE.spec : TORQUE.miss, c.pan);
    return { played: true, inSpec, peakFreqHz: inSpec ? 3400 : 1480 };
  }

  function playPartSeat(partOrMat, cfg) {
    const c = cfg || {}, mat = classifyPartMaterial(partOrMat), ac = startFoley("partSeat", { material: mat });
    if (!ac) return missRes({ material: mat });
    playProfile(ac, SEAT[mat] || SEAT.aluminum, c.pan);
    return { played: true, material: mat };
  }

  // prof: a tone/noise profile such as EPIPHANY_VERBS.HAND_FOLEY[kind]; cfg: { kind, pan }.
  function playFoley(prof, cfg) {
    const c = cfg || {}, ac = startFoley("handFoley", { kind: c.kind });
    if (!ac) return missRes({ kind: c.kind });
    playProfile(ac, prof, c.pan);
    return { played: true, kind: c.kind };
  }

  // playFootstep(surface, opts) or playFootstep({ surface, speed, crouched, left, pitchBias, gainBias }).
  function playFootstep(surfaceOrCfg, opts) {
    const isStr = typeof surfaceOrCfg === "string";
    const c = (isStr ? opts : surfaceOrCfg) || {};
    const surface = normSurface(isStr ? surfaceOrCfg : c.surface);
    if (disposed || muted) return missRes({ surface });
    if (paused) return missRes({ surface, reason: "paused" });
    const ac = ensureCtx();
    if (!ac) return missRes({ surface });
    const m = (c.meta && typeof c.meta === "object") ? c.meta : c;
    const left = !!c.left;
    const pitchBias = clamp(Number.isFinite(m.pitchBias) ? m.pitchBias : (left ? 0.985 : 1.015), 0.8, 1.25);
    const gainBias = clamp(Number.isFinite(m.gainBias) ? m.gainBias : (left ? 0.97 : 1.03), 0.5, 1.5);
    const level = clamp((Number.isFinite(c.speed) ? c.speed : 1.4) / 1.4, 0.35, 1.15) * (c.crouched ? 0.6 : 1);
    const g = level * gainBias * (1 + (Math.random() * 2 - 1) * 0.015);
    const p = pitchBias * (1 + (Math.random() * 2 - 1) * 0.008);
    const f = (0.5 + 0.5 * pitchBias) * (1 + (Math.random() * 2 - 1) * 0.015);
    const pan = Number.isFinite(c.pan) ? c.pan : (left ? -0.11 : 0.11);
    const prof = FOOTSTEPS[surface];
    prof.t.forEach((v) => tone(ac, W[v[0]] || v[0], v[1] * p, v[2] * p, v[3], v[4] * g, v[5], v[6], pan));
    prof.n.forEach((v) => noise(ac, v[0], v[1] * g, W[v[2]] || v[2], v[3] * f * (0.88 + 0.12 * level), v[4] * f, v[5], v[6], v[7], v[8], pan));
    counts.footstep += 1;
    lastFootstepSurface = surface;
    logEvt("footstep", { surface, left, pitchBias, gainBias });
    return { played: true, surface, level, pitchBias, gainBias, left };
  }

  function playCaliperSlide(cfg) {
    const c = cfg || {}, dir = c.direction || "tick", pan = Number.isFinite(c.pan) ? c.pan : 0, ac = startFoley("caliperSlide", { direction: dir });
    if (!ac) return missRes({ direction: dir });
    const dur = dir === "tick" ? 0.026 : 0.085, op = dir === "open";
    noise(ac, dur, dir === "tick" ? 0.026 : 0.032, "bandpass", op ? 2600 : dir === "close" ? 3900 : 3200, op ? 3900 : dir === "close" ? 2400 : 2700, 2.6, 0, 0, 0.004, pan);
    tone(ac, "triangle", op ? 2480 : 2120, op ? 1740 : 1480, 0.022, 0.038, dir === "tick" ? 0 : dur * 0.65, 0.001, pan);
    return { played: true, direction: dir };
  }

  function playDynoValve(cfg) {
    const c = cfg || {}, phase = c.phase || "relief", pan = Number.isFinite(c.pan) ? c.pan : 0, ac = startFoley("dynoValve", { phase, tempC: c.tempC || dyno.tempC });
    if (!ac) return missRes({ phase });
    const st = phase === "start";
    tone(ac, "triangle", 920, 540, 0.045, 0.052, 0, 0.002, pan);
    noise(ac, st ? 0.24 : 0.36, st ? 0.034 : 0.046, "bandpass", st ? 1900 : 2650, st ? 1150 : 1420, 1.7, 0, 0.018, 0.022, pan);
    tone(ac, "sine", 112, st ? 132 : 98, 0.28, 0.038, 0.01, 0.025, pan);
    return { played: true, phase };
  }

  function playBoardroomCue(kind) {
    const cue = kind === "coffee_clink" ? "coffee_clink" : "pen_click", ac = startFoley("boardroomCue", { kind: cue });
    if (!ac) return missRes({ kind: cue });
    playProfile(ac, BOARDROOM[cue]);
    return { played: true, kind: cue };
  }

  // ===================== Bed Helpers & Continuous Dyno Circulation =====================
  const mkGain = (ac, b, v, d) => { const g = track(ac.createGain()); g.gain.setValueAtTime(sGain(v, 0.01), sTime(ac.currentTime)); g.connect(d); b.nodes.push(g); return g; };
  const mkFlt = (ac, b, type, f, q, d) => {
    if (!ac.createBiquadFilter) return d;
    const flt = track(ac.createBiquadFilter()), t = sTime(ac.currentTime);
    flt.type = type; flt.frequency.setValueAtTime(sFreq(f, 400), t);
    if (q) flt.Q?.setValueAtTime?.(clamp(q, 0.1, 20), t);
    flt.connect(d); b.nodes.push(flt); return flt;
  };
  const mkOsc = (ac, b, type, f, v, d) => {
    const t = sTime(ac.currentTime), osc = track(ac.createOscillator()), g = mkGain(ac, b, v, d);
    osc.type = type; osc.frequency.setValueAtTime(sFreq(f, 100), t); osc.connect(g); osc.start(t);
    b.sources.push(osc); b.nodes.push(osc); return { osc, gain: g };
  };
  const mkLfo = (ac, b, f, depth, param) => {
    if (!param) return;
    const t = sTime(ac.currentTime), lfo = track(ac.createOscillator()), dg = track(ac.createGain());
    lfo.type = "sine"; lfo.frequency.setValueAtTime(clamp(f, 0.05, 40), t);
    dg.gain.setValueAtTime(Number.isFinite(depth) ? depth : 1, t);
    lfo.connect(dg); dg.connect(param); lfo.start(t); b.sources.push(lfo); b.nodes.push(lfo, dg);
  };
  const mkNoise = (ac, b, pink, ft, f, q, v, d) => {
    const buf = noiseBuf(ac, pink); if (!buf) return null;
    const t = sTime(ac.currentTime), src = track(ac.createBufferSource()), g = mkGain(ac, b, v, d), flt = mkFlt(ac, b, ft, f, q, g);
    src.buffer = buf; src.loop = true; src.connect(flt); src.start(t); b.sources.push(src); b.nodes.push(src);
    return { src, filter: flt, gain: g };
  };

  function stopDynoBed() { if (!dynoBed) return; const b = dynoBed; dynoBed = null; b.sources.forEach(stopSrc); b.nodes.forEach(release); }
  function ensureDynoBed() {
    if (dynoBed || muted || scene !== "garage" || !dyno.running) return;
    const ac = ensureCtx(); if (!ac) return;
    const t = sTime(ac.currentTime), master = track(ac.createGain());
    master.gain.setValueAtTime(1e-4, t); master.gain.linearRampToValueAtTime(1, t + 0.35); master.connect(ac.destination);
    const b = { master, nodes: [master], sources: [], pumpOsc: null, flowFlt: null };
    b.pumpOsc = mkOsc(ac, b, "triangle", 108, 0.026, mkFlt(ac, b, "lowpass", 240, 0.8, master)).osc;
    b.flowFlt = mkNoise(ac, b, true, "bandpass", 420, 1.1, 0.014, master)?.filter || null;
    dynoBed = b;
  }

  function updateDynoState(info) {
    if (!info) return;
    const running = !!info.running, tempC = clamp(Number.isFinite(info.tempC) ? info.tempC : 22, 15, 130);
    Object.assign(dyno, { running, tempC, strokeMm: clamp(info.strokeMm || 0, 0, 12), completed: !!info.completed });
    if (tempC < 40) dynoRelief = false;
    if (!running || muted || scene !== "garage") { stopDynoBed(); lastDynoT = tempC; return; }
    if (!dynoBed) ensureDynoBed();
    if (dynoBed && ctx) {
      const t = sTime(ctx.currentTime), u = clamp((tempC - 22) / 66, 0, 1);
      dynoBed.pumpOsc.frequency.setTargetAtTime(108 + u * 28, t, 0.12);
      dynoBed.flowFlt?.frequency?.setTargetAtTime?.(420 + u * 340, t, 0.12);
    }
    if (!dynoRelief && tempC >= 82 && lastDynoT < 82) { dynoRelief = true; playDynoValve({ phase: "relief", tempC }); }
    lastDynoT = tempC;
  }

  // ===================== Procedural Opening Score (5:41 AM Michigan Dawn) =====================
  function regMusicShot(srcs, list, ms) {
    const shot = { srcs, nodes: list, cleaned: false, timer: null, cleanup: null };
    shot.cleanup = () => {
      if (shot.cleaned) return;
      shot.cleaned = true; dropT(shot.timer); shot.timer = null;
      shot.srcs.forEach(stopSrc); shot.nodes.forEach(release); musicShots.delete(shot);
    };
    musicShots.add(shot);
    shot.timer = addT(shot.cleanup, Math.max(80, Math.ceil(ms)));
    if (srcs[0]) srcs[0].onended = shot.cleanup;
  }

  function clearMusicShots() { Array.from(musicShots).forEach((s) => s.cleanup()); }

  function playScoreVoice(ac, dest, f, t0, d, pan, hi, lo, q, parts) {
    const list = [], srcs = [];
    let out = dest;
    if (Number.isFinite(pan) && Math.abs(pan) > 0.001 && ac.createStereoPanner) {
      const p = track(ac.createStereoPanner()); p.pan?.setValueAtTime?.(clamp(pan, -1, 1), t0); p.connect(out); out = p; list.push(p);
    }
    if (ac.createBiquadFilter) {
      const flt = track(ac.createBiquadFilter()); flt.type = "lowpass"; flt.frequency.setValueAtTime(hi, t0);
      if (lo) flt.frequency.exponentialRampToValueAtTime(lo, t0 + Math.min(0.55, d * 0.45));
      flt.Q?.setValueAtTime?.(q, t0); flt.connect(out); out = flt; list.push(flt);
    }
    for (let i = 0; i < parts.length; i++) {
      const p = parts[i], osc = track(ac.createOscillator()), g = track(ac.createGain());
      osc.type = p[0]; osc.frequency.setValueAtTime(sFreq(p[1], f), t0);
      g.gain.setValueAtTime(1e-4, t0); g.gain.linearRampToValueAtTime(p[2], t0 + p[3]); g.gain.exponentialRampToValueAtTime(1e-4, t0 + p[4]);
      osc.connect(g); g.connect(out); osc.start(t0); osc.stop(t0 + p[4] + 0.02); srcs.push(osc); list.push(osc, g);
    }
    regMusicShot(srcs, list, ((t0 - sTime(ac.currentTime)) + d + 0.09) * 1000);
  }
  function playRhodesNote(ac, dest, freq, t0, dur, vel, pan) {
    const f = sFreq(freq, 220), d = clamp(dur, 0.4, 4.5), pk = sGain(0.088 * vel, 0.05);
    playScoreVoice(ac, dest, f, t0, d, pan, sFreq(Math.min(1750, f * 4.5), 1400), 0, 0.7, [
      ["sine", f, pk, 0.018, d], ["sine", f * 2, sGain(pk * 0.22, 0.01), 0.008, Math.min(0.42, d * 0.25)], ["triangle", f * 3, sGain(pk * 0.065, 0.004), 0.004, 0.095]
    ]);
  }
  function playGuitarPluck(ac, dest, freq, t0, dur, vel, pan) {
    const f = sFreq(freq, 330), d = clamp(dur, 0.4, 3.2), pk = sGain(0.072 * vel, 0.04);
    playScoreVoice(ac, dest, f, t0, d, pan, sFreq(Math.min(2100, f * 4.2), 1600), sFreq(Math.max(260, f * 1.35), 420), 0.85, [
      ["triangle", f, pk, 0.007, d], ["sine", f * 2, sGain(pk * 0.24, 0.008), 0.005, 0.26]
    ]);
  }

  function stopOpeningMusicImmediate() {
    if (!openingMusic) { clearMusicShots(); return; }
    const m = openingMusic;
    openingMusic = null;
    m.stopImmediate();
    clearMusicShots();
  }

  function buildOpeningMusic(ac, fadeInSec, baseGain) {
    const t0 = sTime(ac.currentTime), target = clamp(SCORE_TARGET_GAIN * baseGain, 0.05, 1.0);
    const fadeGain = track(ac.createGain()), duckGain = track(ac.createGain());
    fadeGain.gain.setValueAtTime(1e-4, t0);
    fadeGain.gain.linearRampToValueAtTime(target, t0 + clamp(fadeInSec, 0.05, 8));
    fadeGain.connect(ac.destination);
    duckGain.gain.setValueAtTime(openingDucked ? SCORE_DUCK_GAIN : 1.0, t0);
    duckGain.connect(fadeGain);
    const m = {
      fadeGain, duckGain, targetGain: target, baseGain,
      nodes: [fadeGain, duckGain], sources: [], intervals: [], fadeTimer: null,
      stopped: false, fadingOut: false, beat: 0, bar: 0, cycle: 0,
      stopImmediate() {
        if (m.stopped) return;
        m.stopped = true; dropT(m.fadeTimer); m.fadeTimer = null;
        m.intervals.forEach(dropI); m.sources.forEach(stopSrc); m.nodes.forEach(release);
        m.intervals.length = m.sources.length = m.nodes.length = 0;
      }
    };
    const warmLP = mkFlt(ac, m, "lowpass", 2250, 0.65, duckGain);
    const bus = mkGain(ac, m, 1.0, warmLP);

    // Subtle stereo warm tape echo tail when AudioContext supports DelayNode
    if (ac.createDelay) {
      [[0.285, 1320, 0.24, 0.19, -0.46], [0.415, 1140, 0.22, 0.16, 0.46]].forEach((d) => {
        const dl = track(ac.createDelay(1.0));
        dl.delayTime?.setValueAtTime?.(d[0], t0);
        let tailOut = warmLP;
        if (ac.createStereoPanner) {
          const pan = track(ac.createStereoPanner());
          pan.pan?.setValueAtTime?.(d[4], t0);
          pan.connect(warmLP);
          tailOut = pan;
          m.nodes.push(pan);
        }
        const wet = mkGain(ac, m, d[3], tailOut);
        const lp = mkFlt(ac, m, "lowpass", d[1], 0.7, wet);
        const fb = mkGain(ac, m, d[2], dl);
        bus.connect(dl);
        dl.connect(lp);
        lp.connect(fb);
        m.nodes.push(dl);
      });
    }

    // Layer A: Deep cello / sub-bass root + warm detuned analog pad
    const b0 = SCORE_BARS[0];
    const bassLP = mkFlt(ac, m, "lowpass", 230, 0.75, bus);
    mkLfo(ac, m, 0.16, 28, bassLP.frequency);
    const bassTri = mkOsc(ac, m, "triangle", b0.b, 0.155, bassLP).osc;
    const bassSub = mkOsc(ac, m, "sine", b0.b, 0.13, bassLP).osc;

    const padLP = mkFlt(ac, m, "lowpass", 520, 0.7, bus);
    mkLfo(ac, m, 0.11, 120, padLP.frequency);
    const padVoices = [[0, "triangle", 0.9975, 0.052], [0, "sine", 1.0025, 0.048], [1, "triangle", 0.9978, 0.04], [1, "sine", 1.0022, 0.036]]
      .map((v) => [mkOsc(ac, m, v[1], b0.p[v[0]] * v[2], v[3], padLP).osc, v[0], v[2]]);
    const chordPans = [-0.26, -0.09, 0.11, 0.28];
    const scheduleBeat = () => {
      if (m.stopped || m.fadingOut || muted || paused || !ctx || ctx.state === "suspended") return;
      const now = sTime(ctx.currentTime), bar = SCORE_BARS[m.bar % SCORE_BARS.length], beatInBar = m.beat % 4;
      if (beatInBar === 0) {
        bassTri.frequency.setTargetAtTime(sFreq(bar.b, 73.42), now, 0.18);
        bassSub.frequency.setTargetAtTime(sFreq(bar.b, 73.42), now, 0.18);
        padVoices.forEach((v) => v[0].frequency.setTargetAtTime(sFreq(bar.p[v[1]] * v[2], 146.83), now, 0.26));
        bar.c.forEach((f, idx) => playRhodesNote(ctx, bus, f, now + 0.012 + idx * 0.054, SCORE_BEAT_SEC * 3.7, 0.92 - idx * 0.04, chordPans[idx % 4]));
      }
      const phrase = (m.cycle % 2 === 0) ? bar.a : bar.b2;
      for (let i = 0; i < phrase.length; i++) {
        const ev = phrase[i];
        if (ev[0] >= beatInBar && ev[0] < beatInBar + 1) {
          playGuitarPluck(ctx, bus, ev[1], now + (ev[0] - beatInBar) * SCORE_BEAT_SEC + 0.015, SCORE_BEAT_SEC * 2.35, ev[2], ((m.bar + i) % 2 === 0) ? -0.22 : 0.24);
        }
      }
      m.beat += 1;
      if (m.beat % 4 === 0) { m.bar += 1; if (m.bar % SCORE_BARS.length === 0) m.cycle += 1; }
    };

    scheduleBeat();
    m.intervals.push(addI(scheduleBeat, SCORE_BEAT_MS));
    return m;
  }

  function finishOpeningLaunch(ac) {
    if (disposed || muted || paused || !openingWanted) return false;
    if (openingMusic && !openingMusic.stopped && !openingMusic.fadingOut) return true;
    if (openingMusic) stopOpeningMusicImmediate();
    openingMusic = buildOpeningMusic(ac, openingFadeInSec, openingBaseGain);
    counts.openingStarts += 1;
    logEvt("opening_music_start", { fadeInSec: openingFadeInSec, ducked: openingDucked });
    return true;
  }

  function launchOpeningMusic(fromGesture) {
    if (disposed || muted || paused || !openingWanted) return false;
    if (openingMusic && !openingMusic.stopped && !openingMusic.fadingOut) return true;
    const ac = createCtxIfNeeded();
    if (!ac) return false;
    if (ac.state === "suspended") {
      if (!fromGesture && !hasGesture()) {
        hookGesture();
        return false;
      }
      if (openingResuming) return false;
      let res = null;
      try { res = ac.resume?.(); } catch (_) { res = null; }
      if (ac.state === "running") return finishOpeningLaunch(ac);
      if (res && typeof res.then === "function") {
        openingResuming = true;
        res.then(() => {
          openingResuming = false;
          if (ac.state === "running") finishOpeningLaunch(ac);
          else if (!disposed && openingWanted) hookGesture();
        }, () => {
          openingResuming = false;
          if (!disposed && openingWanted) hookGesture();
        });
        return false;
      }
      if (!allowEarly && !fromGesture) {
        hookGesture();
        return false;
      }
    }
    return finishOpeningLaunch(ac);
  }

  function startOpeningMusic(opts) {
    if (disposed) return getStatus();
    const c = (typeof opts === "object" && opts) ? opts : {};
    openingFadeInSec = clamp(c.fadeInSec !== undefined ? c.fadeInSec : 1.5, 0.05, 8);
    openingBaseGain = clamp(c.gain !== undefined ? c.gain : 1.0, 0.05, 1.5);
    if (openingMusic && !openingMusic.stopped && !openingMusic.fadingOut) {
      openingWanted = true;
      return getStatus();
    }
    openingWanted = true;
    if (!muted && !paused) launchOpeningMusic(false);
    return getStatus();
  }

  function stopOpeningMusic(opts) {
    const c = (typeof opts === "number") ? { fadeOutSec: opts } : ((opts && typeof opts === "object") ? opts : {});
    const imm = !!c.immediate;
    const fadeSec = clamp(c.fadeOutSec !== undefined ? c.fadeOutSec : 4.0, 0, 12);
    openingWanted = false;
    if (!openingMusic || openingMusic.stopped) {
      stopOpeningMusicImmediate();
      return getStatus();
    }
    if (imm || !ctx || fadeSec <= 0.02) {
      stopOpeningMusicImmediate();
      logEvt("opening_music_stop", { immediate: true });
      return getStatus();
    }
    const m = openingMusic;
    m.fadingOut = true;
    dropT(m.fadeTimer);
    const now = sTime(ctx.currentTime);
    try {
      m.fadeGain.gain.cancelScheduledValues(now);
      const cur = Number.isFinite(m.fadeGain.gain.value) ? Math.max(1e-4, m.fadeGain.gain.value) : m.targetGain;
      m.fadeGain.gain.setValueAtTime(cur, now);
      m.fadeGain.gain.linearRampToValueAtTime(Math.max(1e-4, cur * 0.25), now + fadeSec * 0.55);
      m.fadeGain.gain.exponentialRampToValueAtTime(1e-4, now + fadeSec);
    } catch (_) {}
    m.fadeTimer = addT(() => {
      if (openingMusic === m) stopOpeningMusicImmediate();
      else m.stopImmediate();
    }, Math.ceil(fadeSec * 1000) + 80);
    logEvt("opening_music_fadeout", { fadeOutSec: fadeSec });
    return getStatus();
  }

  function setOpeningMusicDucked(flag) {
    const next = !!flag;
    if (next === openingDucked) return openingDucked;
    openingDucked = next;
    if (openingMusic && !openingMusic.stopped && ctx) {
      const now = sTime(ctx.currentTime);
      const target = openingDucked ? SCORE_DUCK_GAIN : 1.0;
      const tc = openingDucked ? 0.14 : 0.34;
      try { openingMusic.duckGain.gain.setTargetAtTime(target, now, tc); } catch (_) {}
    }
    return openingDucked;
  }

  // ===================== Scene-Aware Ambient Beds (600ms Crossfade) =====================
  function buildBed(ac, name) {
    const t0 = sTime(ac.currentTime), master = track(ac.createGain());
    master.gain.setValueAtTime(1e-4, t0); master.gain.linearRampToValueAtTime(1, t0 + CROSSFADE_SEC); master.connect(ac.destination);
    const b = {
      scene: name, master, nodes: [master], sources: [], intervals: [], fadeTimer: null, stopped: false, update: null,
      stopImmediate() {
        if (b.stopped) return;
        b.stopped = true; dropT(b.fadeTimer); b.fadeTimer = null;
        b.intervals.forEach(dropI); b.sources.forEach(stopSrc); b.nodes.forEach(release);
        b.intervals.length = b.sources.length = b.nodes.length = 0;
      }
    };

    if (name === "garage") {
      // Warm 60 Hz fluorescent shop ballast + subtle refrigerator hum + night highway hum / dawn bird hints
      const lp = mkFlt(ac, b, "lowpass", 280, 0.7, master);
      mkOsc(ac, b, "sine", 60, 0.0125, lp); mkOsc(ac, b, "sine", 120, 0.0044, lp); mkOsc(ac, b, "triangle", 180, 0.0014, lp);
      mkOsc(ac, b, "triangle", 118, 0.0032, mkFlt(ac, b, "lowpass", 220, 0.8, master));
      const hwy = mkNoise(ac, b, true, "lowpass", 195, 0.65, garageTod === "night" ? 0.0085 : 0.0032, master);
      if (hwy?.filter?.frequency) mkLfo(ac, b, 0.08, 32, hwy.filter.frequency);
      let bIdx = 0;
      b.intervals.push(addI(() => {
        if (b.stopped || muted || paused || scene !== "garage" || garageTod !== "dawn" || !ctx) return;
        const pan = (++bIdx % 2 === 0) ? 0.52 : -0.55, f = 3120 + (bIdx % 3) * 165;
        tone(ctx, "sine", f, f + 540, 0.048, 0.009, 0, 0.008, pan);
        tone(ctx, "sine", f + 340, f - 150, 0.056, 0.0075, 0.085, 0.008, pan);
      }, 9200));
      b.setTod = (tod) => {
        if (b.stopped || !ctx || !hwy?.gain) return;
        hwy.gain.gain.setTargetAtTime(sGain(tod === "night" ? 0.0085 : 0.0032, 0.0032), sTime(ctx.currentTime), 0.45);
      };
    } else if (name === "plant_lot") {
      // Pre-dawn Michigan parking-lot cold air breeze + faint distant plant-wall hum
      const air = mkNoise(ac, b, true, "bandpass", 360, 0.75, 0.0085, master);
      if (air?.filter?.frequency) mkLfo(ac, b, 0.12, 85, air.filter.frequency);
      mkOsc(ac, b, "sine", 58, 0.0045, mkFlt(ac, b, "lowpass", 140, 0.7, master));
    } else if (name === "plant_entrance") {
      // Break room / hallway: warm 120 Hz fluorescent ballast hum + soft distant ventilation airflow
      const bLp = mkFlt(ac, b, "lowpass", 260, 0.7, master);
      mkOsc(ac, b, "sine", 120, 0.0105, bLp); mkOsc(ac, b, "sine", 60, 0.0042, bLp); mkOsc(ac, b, "sine", 240, 0.002, bLp);
      const vent = mkNoise(ac, b, true, "bandpass", 540, 0.65, 0.0095, master);
      if (vent?.filter?.frequency) mkLfo(ac, b, 0.09, 45, vent.filter.frequency);
      mkNoise(ac, b, true, "lowpass", 210, 0.7, 0.0055, master);
    } else if (name === "plant_floor") {
      // Wide-bay industrial air-handler + press-line rumble + ~0.33 Hz muffled stamping press thump
      const airG = mkGain(ac, b, lineRunning ? 0.015 : 0.0065, master);
      mkNoise(ac, b, true, "lowpass", 290, 0.7, 0.85, airG);
      mkNoise(ac, b, true, "bandpass", 520, 0.75, 0.36, airG);
      mkOsc(ac, b, "sine", 120, 0.0058, mkFlt(ac, b, "lowpass", 240, 0.7, master));
      const lineG = mkGain(ac, b, lineRunning ? 0.016 : 1e-4, master);
      mkOsc(ac, b, "triangle", 58, 0.55, mkFlt(ac, b, "lowpass", 140, 0.8, lineG));
      mkNoise(ac, b, true, "bandpass", 145, 1.1, 0.65, lineG);
      let pStep = 0;
      b.intervals.push(addI(() => {
        if (b.stopped || muted || paused || scene !== "plant_floor" || !lineRunning || !ctx) return;
        const pan = (++pStep % 2 === 0) ? -0.28 : 0.24;
        tone(ctx, "sine", 74, 38, 0.24, 0.036, 0, 0.012, pan);
        noise(ctx, 0.16, 0.016, "lowpass", 190, 95, 0.8, 1, 0.008, 0.014, pan);
      }, 3000));
      b.setLine = (on) => {
        if (b.stopped || !ctx) return;
        const t = sTime(ctx.currentTime);
        lineG.gain.setTargetAtTime(sGain(on ? 0.016 : 1e-4, 1e-4), t, 0.35);
        airG.gain.setTargetAtTime(sGain(on ? 0.015 : 0.0065, 0.0065), t, 0.35);
      };
    } else if (name === "depot_lot") {
      // Michigan 6:00 AM diesel truck idle (62 Hz) + dawn breeze + distant sparrow chirp
      const diesel = mkOsc(ac, b, "sawtooth", 62, 0.022, mkFlt(ac, b, "lowpass", 135, 0.9, master));
      mkLfo(ac, b, 6.8, 4.2, diesel.osc.frequency);
      const wind = mkNoise(ac, b, true, "bandpass", 430, 0.85, 0.017, master);
      if (wind?.filter?.frequency) mkLfo(ac, b, 0.14, 125, wind.filter.frequency);
      let idx = 0;
      b.intervals.push(addI(() => {
        if (b.stopped || muted || paused || scene !== "depot_lot" || !ctx) return;
        const pan = (++idx % 2 === 0) ? 0.42 : -0.38, f = 3650 + (idx % 3) * 190;
        tone(ctx, "sine", f, f + 620, 0.055, 0.016, 0, 0.008, pan);
        tone(ctx, "sine", f + 480, f - 140, 0.068, 0.014, 0.095, 0.008, pan);
      }, 5400));
    } else if (name === "boardroom") {
      // 18th-floor conditioned HVAC air whisper + muffled Detroit city-far-below hum (-40 dB)
      mkNoise(ac, b, true, "lowpass", 320, 0.7, 0.01, master);
      const clp = mkFlt(ac, b, "lowpass", 170, 0.7, master);
      mkOsc(ac, b, "sine", 86, 0.0085, clp); mkOsc(ac, b, "sine", 129, 0.0038, clp);
    } else if (name === "factory") {
      // Haas 12K RPM CNC spindle harmonic whine + galvanized roller rumble + pneumatic puffs
      const spG = mkGain(ac, b, 0.016, master), rG = mkGain(ac, b, 0.015, master);
      const spBp = mkFlt(ac, b, "bandpass", 820, 2.2, spG);
      mkOsc(ac, b, "triangle", 200, 0.55, spBp);
      const harm = mkOsc(ac, b, "sine", 800, 0.65, spBp);
      mkLfo(ac, b, 0.36, 42, harm.osc.frequency);
      mkNoise(ac, b, true, "bandpass", 165, 1.2, 0.85, rG);
      mkOsc(ac, b, "sine", 54, 0.45, rG);
      let pIdx = 0;
      b.intervals.push(addI(() => {
        if (b.stopped || muted || paused || scene !== "factory" || !ctx) return;
        const air = fac.activeAssemblyCount + fac.activeWashCount; if (air <= 0) return;
        const dist = clamp(18 / Math.max(8, fac.cameraDistance), 0.35, 1);
        noise(ctx, 0.16, clamp(0.022 * dist * Math.min(1.4, 0.75 + air * 0.15), 0.006, 0.036), "bandpass", 2750, 1350, 1.8, 0, 0, 0.012, (++pIdx % 2 === 0) ? 0.32 : -0.32);
      }, 2900));
      b.update = (tel) => {
        if (b.stopped || !ctx) return;
        const t = sTime(ctx.currentTime), st = clamp(0.75 + ((tel.stage || 2) - 2) * 0.14, 0.75, 1.25);
        const dist = clamp(18 / Math.max(8, tel.cameraDistance || 16), 0.32, 1);
        const cnc = clamp(tel.runningCncCount || 0, 0, 12), conv = clamp(tel.conveyorCount || 0, 0, 40);
        spG.gain.setTargetAtTime(sGain(cnc > 0 ? clamp(0.009 + Math.min(cnc, 6) * 0.0024, 0.006, 0.026) * st * dist : 1e-4, 1e-4), t, 0.18);
        harm.osc.frequency.setTargetAtTime(sFreq(780 + Math.min(cnc, 6) * 28 + ((tel.stage || 2) - 2) * 22, 800), t, 0.18);
        rG.gain.setTargetAtTime(sGain(conv > 0 ? clamp(0.008 + Math.min(conv, 20) * 0.0007, 0.005, 0.024) * dist : 1e-4, 1e-4), t, 0.18);
      };
      b.update(fac);
    }
    return b;
  }

  function fadeOutBed(b, imm) {
    if (!b || b.stopped) return;
    if (imm || !ctx) { b.stopImmediate(); return; }
    const now = sTime(ctx.currentTime);
    try {
      b.master.gain.cancelScheduledValues(now);
      b.master.gain.setValueAtTime(Number.isFinite(b.master.gain.value) ? Math.max(1e-4, b.master.gain.value) : 1, now);
      b.master.gain.linearRampToValueAtTime(1e-4, now + CROSSFADE_SEC);
    } catch (_) {}
    fading.push(b);
    b.fadeTimer = addT(() => { b.stopImmediate(); const i = fading.indexOf(b); if (i !== -1) fading.splice(i, 1); }, CROSSFADE_MS + 45);
  }

  const stopAllBeds = () => { if (activeBed) { activeBed.stopImmediate(); activeBed = null; } while (fading.length) fading.pop().stopImmediate(); stopDynoBed(); };
  const startBed = (name) => { if (!muted && !disposed && name !== "muted") { const ac = ensureCtx(); if (ac) activeBed = buildBed(ac, name); } };

  function setLineRunning(flag) {
    lineRunning = !!flag;
    if (activeBed?.setLine) activeBed.setLine(lineRunning);
    logEvt("line_running", { running: lineRunning });
    return lineRunning;
  }

  function setTimeOfDay(tod) {
    garageTod = normTod(tod);
    if (activeBed?.setTod) activeBed.setTod(garageTod);
    logEvt("time_of_day", { timeOfDay: garageTod });
    return garageTod;
  }

  function setScene(name, sOpts) {
    const next = normScene(name), imm = !!sOpts?.immediate;
    if (sOpts && sOpts.timeOfDay !== undefined) { garageTod = normTod(sOpts.timeOfDay); if (activeBed?.setTod) activeBed.setTod(garageTod); }
    if (sOpts && sOpts.lineRunning !== undefined) { lineRunning = !!sOpts.lineRunning; if (activeBed?.setLine) activeBed.setLine(lineRunning); }
    if (next === scene && ((next === "muted" && !activeBed) || (next !== "muted" && (activeBed || muted)))) return getStatus();
    scene = next; counts.sceneChanges += 1; logEvt("scene", { scene: next });
    if (next !== "garage") stopDynoBed();
    if (activeBed) { const prev = activeBed; activeBed = null; fadeOutBed(prev, imm || muted); }
    if (next === "muted" || muted) { if (imm || muted) stopAllBeds(); return getStatus(); }
    startBed(next);
    if (next === "garage" && dyno.running) ensureDynoBed();
    return getStatus();
  }

  // Pauses all sound where it is (the game's pause): the context's clock stops, and resumes from the same sample.
  function setPaused(flag) {
    paused = !!flag;
    if (!ctx) {
      if (!paused && !muted && !disposed && openingWanted && !openingMusic) launchOpeningMusic(false);
      return paused;
    }
    try { (paused ? ctx.suspend?.() : ctx.resume?.())?.catch?.(() => {}); } catch (_) {}
    if (!paused && !muted && !disposed && openingWanted && !openingMusic) launchOpeningMusic(false);
    return paused;
  }

  function setMuted(flag) {
    const next = !!flag; if (next === muted) return muted;
    muted = next;
    if (muted) {
      if (openingMusic && openingMusic.fadingOut) openingWanted = false;
      stopAllBeds();
      stopOpeningMusicImmediate();
      Array.from(shots).forEach((s) => s.cleanup());
    } else if (!disposed) {
      if (scene !== "muted") { startBed(scene); if (scene === "garage" && dyno.running) ensureDynoBed(); }
      if (openingWanted && !paused && !openingMusic) launchOpeningMusic(false);
    }
    return muted;
  }

  function updateFactoryState(info) {
    if (!info || typeof info !== "object") return;
    if (Number.isFinite(info.stage)) fac.stage = clamp(info.stage, 1, 5);
    ["runningCncCount", "activeWashCount", "activeAssemblyCount", "conveyorCount"].forEach((k) => { if (Number.isFinite(info[k])) fac[k] = Math.max(0, info[k]); });
    if (Number.isFinite(info.cameraDistance)) fac.cameraDistance = clamp(info.cameraDistance, 4, 90);
    if (activeBed?.scene === "factory" && activeBed.update) activeBed.update(fac);
  }

  function dispose() {
    disposed = true; openingWanted = false;
    if (unhookGesture) unhookGesture();
    stopAllBeds();
    stopOpeningMusicImmediate();
    Array.from(shots).forEach((s) => s.cleanup());
    Array.from(timers).forEach(dropT); Array.from(ints).forEach(dropI); Array.from(nodes).forEach(release);
    scene = "muted"; wBuf = pBuf = null;
  }

  function getStatus() {
    let bedCount = activeBed ? activeBed.nodes.length : 0; fading.forEach((b) => { bedCount += b.nodes.length; });
    let shotCount = 0; shots.forEach((s) => { shotCount += s.nodes.length; });
    let musicCount = openingMusic ? openingMusic.nodes.length : 0;
    musicShots.forEach((s) => { musicCount += s.nodes.length; });
    const openingActive = !!(openingMusic && !openingMusic.stopped);
    const openingGain = openingActive
      ? (openingMusic.fadingOut ? 0 : +(openingMusic.targetGain * (openingDucked ? SCORE_DUCK_GAIN : 1.0)).toFixed(4))
      : 0;
    return {
      scene, muted, paused, disposed, contextState: ctx ? (ctx.state || "running") : "idle",
      activeNodes: nodes.size, activeBedNodes: bedCount, activeOneShotNodes: shotCount,
      activeDynoNodes: dynoBed ? dynoBed.nodes.length : 0, activeOpeningMusicNodes: musicCount,
      openingMusicActive: openingActive,
      openingMusicPending: !!(openingWanted && !openingActive && !muted && !disposed),
      openingMusicFadingOut: !!(openingActive && openingMusic.fadingOut),
      openingMusicDucked: !!openingDucked,
      openingMusicGain: openingGain,
      totalCreatedNodes: created, totalDisconnectedNodes: disconn, crossfadeMs: CROSSFADE_MS,
      dynoRunning: !!(dyno.running && dynoBed), lineRunning, timeOfDay: garageTod, lastFootstepSurface,
      factoryTelemetry: { ...fac },
      eventCounts: { ...counts }, recentEvents: events.slice()
    };
  }

  return {
    setScene, setLineRunning, setTimeOfDay, setMuted, setPaused, isMuted: () => muted, playTorqueClick, playPartSeat, playFoley, playCaliperSlide,
    playFootstep, playDynoValve, playBoardroomCue, updateDynoState, updateFactoryState,
    startOpeningMusic, stopOpeningMusic, setOpeningMusicDucked, dispose, getStatus
  };
}

return Object.assign(createSpatialAudioEngine(), {
  SCENE_NAMES: SCENE_NAMES.slice(), FOOTSTEP_SURFACES: FOOTSTEP_SURFACES.slice(), CROSSFADE_MS, PART_MATERIAL_MAP: { ...PART_MATERIAL_MAP },
  classifyPartMaterial, createSpatialAudioEngine
});
});
