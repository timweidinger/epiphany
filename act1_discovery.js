/* Epiphany Act 1, "The Discovery": first-person 3D interactions for the story steps in act1_story.js.
 * Stage 1: the pay stub, the leak, the dye, the engine run and the UV trace.
 * Everything here is an object in the garage that moves; nothing is a panel or an overlay.
 * Design: ACT1_STORY.md. Enabled with the developer switch localStorage "epiphany_dev_discovery" = "1" until every stage is built.
 */
(function () {
  "use strict";

  const STORY = window.EPIPHANY_ACT1_STORY;
  const SIM = window.EPIPHANY_SIM;

  function enabled() {
    // A developer switch like the others in the game: localStorage "epiphany_dev_discovery" = "1".
    try { return localStorage.getItem("epiphany_dev_discovery") === "1"; } catch (_) { return false; }
  }

  // World positions, measured by raycasting the garage model.
  const P = {
    stub: [0.42, 0.9035, -2.22], stubYaw: 0.18,
    fob: [0.63, 0.901, -2.162],
    thermoRest: [-0.1, 0.906, -2.2],
    lockerBox: [1.12, 0.0, -1.78],
    cardboard: [-1.42, 0.004, -1.5], cardboardSize: [1.16, 1.1], cardboardSlide: 0.5,
    drip: [-1.45, 0.19, -1.72],
    towelRoll: [-0.56, 0.9, -2.21],
    dyeRest: [-0.38, 0.9, -2.2], jugRest: [-0.42, 0.0, -1.96], flashRest: [-0.25, 0.9135, -2.19],
    reservoir: [-0.89, 0.70, -1.125], reservoirTop: 0.795, reservoirCap: [-0.89, 0.803, -1.125], reservoirMinY: 0.595,
    hoseClip: [-1.575, 0.818, -1.4],
    valve: [-1.645, 0.822, -1.24],
    lean: { pos: [-1.36, 1.02, -1.2], look: [-1.585, 0.84, -1.385] },
    clock: [-0.62, 2.26, -3.13],
    lightSwitch: [3.39, 1.3, -0.38],
    door: { z: 3.087, y0: 0.0, lift: 2.08, clipY: 2.32, handle: [0.5, 0.42, 3.06] },
    tailpipe: [-1.45, 0.24, 2.42],
    crouch: { pos: [-0.62, 0.34, -2.0], look: [-1.45, 0.02, -1.9] },
    doorStand: { pos: [0.5, 1.5, 1.75], look: [0.5, 1.0, 3.08] }
  };

  // P was measured on the old room and the old car. garage_world.js moves the bench group, and epi-garage's car
  // replaced the old one, so each group of positions is re-anchored to the node it belongs to, once.
  const OLD = { valve: [-1.645, 0.822, -1.24], reservoirTop: [-0.89, 0.795, -1.125], cock: [-1.2, 0.205, -1.655], drip: [-1.45, 0.19, -1.72] };
  let anchors = null;
  function anchorToGarage(THREE, scene) {
    if (anchors) return anchors;
    const GW = window.EPIPHANY_GARAGE_WORLD;
    const moved = function (name) { return GW && GW.movePoint ? GW.movePoint(name, [0, 0, 0]) : [0, 0, 0]; };
    const box = function (name) { const o = scene.getObjectByName(name); if (!o) return null; o.updateWorldMatrix(true, true); const b = new THREE.Box3().setFromObject(o); return b.isEmpty() ? null : b; };
    const at = function (name) { const o = scene.getObjectByName(name); if (!o) return null; const v = new THREE.Vector3(); o.getWorldPosition(v); return [v.x, v.y, v.z]; };
    const sub = function (a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; };
    const shift = function (list, d) { list.forEach(function (p) { p[0] += d[0]; p[1] += d[1]; p[2] += d[2]; }); };
    const set = function (p, v) { p[0] = v[0]; p[1] = v[1]; p[2] = v[2]; };
    const valve = at("stock_valve") || OLD.valve;
    const res = box("coolant_reservoir");
    const resCapBox = box("coolant_reservoir_cap");
    const resTop = res ? [(res.min.x + res.max.x) / 2, res.max.y, (res.min.z + res.max.z) / 2] : OLD.reservoirTop;
    const resCapCenter = resCapBox
      ? [(resCapBox.min.x + resCapBox.max.x) / 2, (resCapBox.min.y + resCapBox.max.y) / 2, (resCapBox.min.z + resCapBox.max.z) / 2]
      : [resTop[0], resTop[1] + 0.008, resTop[2]];
    const cock = at("radiator_drain_cock") || OLD.cock;
    const pan = box("drain_pan");
    const drip = pan ? [(pan.min.x + pan.max.x) / 2, OLD.drip[1], (pan.min.z + pan.max.z) / 2] : OLD.drip;
    const car = box("prop_car");
    const hose = box("stock_valve_hose_radiator");
    const a = {
      bench: moved("workbench"), shelf: moved("metal_shelving"), valve: valve, cock: sub(cock, OLD.cock),
      car: car ? { min: [car.min.x, car.min.y, car.min.z], max: [car.max.x, car.max.y, car.max.z] } : null
    };
    // The bench: everything on and around it moves with the bench group.
    shift([P.stub, P.fob, P.thermoRest, P.dyeRest, P.flashRest, P.jugRest, P.lockerBox], a.bench);
    // The towel roll sits well clear of the bench lamp (epi-shaders: closer, it reads white and blooms), in the free
    // back corner at the bench's right end.
    set(P.towelRoll, [a.bench[0] + 0.9, 0.9, -2.78]);
    // The engine bay: the valve, the reservoir, the hose the thermometer clips to, and the views onto them. The
    // valve sits on the driver's side, so the player leans in from the left aisle.
    set(P.valve, valve);
    if (res) {
      set(P.reservoir, [(res.min.x + res.max.x) / 2, (res.min.y + res.max.y) / 2, (res.min.z + res.max.z) / 2]);
      P.reservoirMinY = res.min.y;
    } else {
      shift([P.reservoir], sub(resTop, OLD.reservoirTop));
      P.reservoirMinY = P.reservoir[1] - 0.105;
    }
    P.reservoirTop = resTop[1];
    set(P.reservoirCap, resCapCenter);
    set(P.hoseClip, hose ? [(hose.min.x + hose.max.x) / 2, hose.max.y - 0.01, (hose.min.z + hose.max.z) / 2] : [valve[0] - 0.06, valve[1] - 0.03, valve[2] - 0.15]);
    P.lean.pos = [valve[0] - 0.5, valve[1] + 0.45, valve[2] + 0.1]; P.lean.look = [valve[0] + 0.02, valve[1] + 0.02, valve[2] - 0.04];
    // Under the car: the drip falls where epi-garage put the drain pan; the cardboard goes under it.
    const dd = sub(drip, OLD.drip);
    shift([P.drip, P.cardboard], dd);
    if (a.car) a.car = { min: [car.min.x, car.min.y, car.min.z], max: [car.max.x, car.max.y, car.max.z] };
    // Crouched low in front of the nose, peering cleanly under the bumper lip so both the underside drip point and cardboard puddle are unobstructed.
    P.crouch.pos = [drip[0] + 0.14, 0.155, (a.car ? a.car.min[2] : drip[2] - 0.75) - 0.42]; P.crouch.look = [drip[0], 0.068, drip[2]];
    if (a.car) set(P.tailpipe, [a.car.min[0] + 0.45, 0.24, a.car.max[2] + 0.05]);
    anchors = a;
    return a;
  }
  // epi-garage's own valve, reservoir cap/level and drain pan stay hidden while the discovery's working copies are in use.
  // Keep coolant_reservoir itself visible so the translucent tank wraps the rising coolant level cleanly.
  const CAR_HIDDEN = ["stock_valve", "coolant_reservoir_cap", "coolant_reservoir_level", "drain_pan"];

  function create(ctx) {
    const THREE = ctx.THREE;
    const scene = ctx.scene;
    const camera = ctx.camera;
    const V = function (a) { return new THREE.Vector3(a[0], a[1], a[2]); };
    const anchor = anchorToGarage(THREE, scene);
    const hiddenNodes = [];
    scene.traverse(function (o) { if (CAR_HIDDEN.indexOf(o.name) !== -1 && o.visible) hiddenNodes.push(o); });
    hiddenNodes.forEach(function (o) { o.visible = false; });
    const resTankNode = scene.getObjectByName("coolant_reservoir");
    const resTankSaved = resTankNode ? {
      renderOrder: resTankNode.renderOrder,
      depthWrite: resTankNode.material ? resTankNode.material.depthWrite : undefined
    } : null;
    if (resTankNode) {
      resTankNode.renderOrder = 2;
      if (resTankNode.material && !Array.isArray(resTankNode.material)) resTankNode.material.depthWrite = false;
    }
    const group = new THREE.Group();
    group.name = "act1_discovery";
    scene.add(group);

    const disposables = [];
    function own(x) { disposables.push(x); return x; }
    function ease(k) { k = Math.max(0, Math.min(1, k)); return k * k * (3 - 2 * k); }

    // S mirrors the game state's act1 object. The sim owns the clock, the cash and the save;
    // every change goes through SIM.act1Advance or SIM.act1SetFlag and back into the game state.
    let S = STORY.createState();
    let active = false;
    let now = 0;
    let lastProgressAt = 0;

    function commit(next) { ctx.setState(next); S = next.act1; }
    function setFlag(flag, value) { if (!!S.flags[flag] !== !!value) commit(SIM.act1SetFlag(ctx.getState(), flag, value)); }

    // ---------- Tweens ----------
    const tweens = [];
    function tween(dur, fn, done) {
      const t = { t: 0, dur: Math.max(0.0001, dur), fn: fn, done: done };
      tweens.push(t);
      fn(0);
      return t;
    }
    function tickTweens(dt) {
      for (let i = tweens.length - 1; i >= 0; i--) {
        const t = tweens[i];
        t.t += dt;
        const k = Math.min(1, t.t / t.dur);
        t.fn(k);
        if (k >= 1) { tweens.splice(i, 1); if (t.done) t.done(); }
      }
    }
    function after(sec, fn) { tween(sec, function () {}, fn); }

    // ---------- Sound: small synthesized foley, no audio files ----------
    let ac = null;
    let masterGain = null;
    const loops = {};
    function audioOn() {
      if (ctx.audio && ctx.audio.isMuted && ctx.audio.isMuted()) return false;
      if (!ac) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return false;
        try { ac = new AC(); masterGain = ac.createGain(); masterGain.gain.value = 0.55; masterGain.connect(ac.destination); } catch (_) { ac = null; return false; }
      }
      if (ac.state === "suspended") { try { ac.resume(); } catch (_) {} }
      return true;
    }
    function noiseBuffer(sec) {
      const b = ac.createBuffer(1, Math.floor(ac.sampleRate * sec), ac.sampleRate);
      const d = b.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
      return b;
    }
    function blip(f0, f1, dur, gain, type, delay) {
      if (!audioOn()) return;
      const t0 = ac.currentTime + (delay || 0);
      const o = ac.createOscillator();
      const g = ac.createGain();
      o.type = type || "sine";
      o.frequency.setValueAtTime(f0, t0);
      o.frequency.exponentialRampToValueAtTime(Math.max(20, f1), t0 + dur);
      g.gain.setValueAtTime(0.0001, t0);
      g.gain.exponentialRampToValueAtTime(gain, t0 + 0.006);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
      o.connect(g); g.connect(masterGain);
      o.start(t0); o.stop(t0 + dur + 0.02);
      o.onended = function () { o.disconnect(); g.disconnect(); };
    }
    function burst(dur, gain, type, freq, q, delay) {
      if (!audioOn()) return;
      const t0 = ac.currentTime + (delay || 0);
      const src = ac.createBufferSource();
      src.buffer = noiseBuffer(dur + 0.05);
      const f = ac.createBiquadFilter();
      f.type = type || "bandpass"; f.frequency.value = freq || 1200; f.Q.value = q || 0.8;
      const g = ac.createGain();
      g.gain.setValueAtTime(0.0001, t0);
      g.gain.exponentialRampToValueAtTime(gain, t0 + 0.012);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
      src.connect(f); f.connect(g); g.connect(masterGain);
      src.start(t0); src.stop(t0 + dur + 0.04);
      src.onended = function () { src.disconnect(); f.disconnect(); g.disconnect(); };
    }
    // A named loop of filtered noise plus optional low oscillators; setLoop(name, 0) fades it out and frees it.
    function setLoop(name, level, spec) {
      let L = loops[name];
      if (!L) {
        if (level <= 0 || !audioOn()) return;
        L = { nodes: [], gain: ac.createGain() };
        L.gain.gain.value = 0.0001;
        L.gain.connect(masterGain);
        const src = ac.createBufferSource();
        src.buffer = noiseBuffer(1.7); src.loop = true;
        const f = ac.createBiquadFilter();
        f.type = spec.type || "lowpass"; f.frequency.value = spec.freq || 400; f.Q.value = spec.q || 0.7;
        const ng = ac.createGain(); ng.gain.value = spec.noise == null ? 1 : spec.noise;
        src.connect(f); f.connect(ng); ng.connect(L.gain); src.start();
        L.nodes.push(src, f, ng);
        (spec.osc || []).forEach(function (o) {
          const osc = ac.createOscillator(); osc.type = o[1] || "sawtooth"; osc.frequency.value = o[0];
          const og = ac.createGain(); og.gain.value = o[2];
          const lp = ac.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = o[3] || 220;
          osc.connect(lp); lp.connect(og); og.connect(L.gain); osc.start();
          L.nodes.push(osc, og, lp);
        });
        if (spec.am) {
          const lfo = ac.createOscillator(); lfo.frequency.value = spec.am[0];
          const lg = ac.createGain(); lg.gain.value = spec.am[1];
          lfo.connect(lg); lg.connect(L.gain.gain); lfo.start();
          L.nodes.push(lfo, lg);
        }
        loops[name] = L;
      }
      if (!ac) return;
      L.gain.gain.cancelScheduledValues(ac.currentTime);
      L.gain.gain.setTargetAtTime(Math.max(0.0001, level), ac.currentTime, 0.08);
      if (level <= 0) {
        delete loops[name];
        ctx.gameTime.after(0.5, function () {
          L.nodes.forEach(function (n) { try { if (n.stop) n.stop(); } catch (_) {} try { n.disconnect(); } catch (_) {} });
          try { L.gain.disconnect(); } catch (_) {}
        });
      }
    }
    function distGain(pos, near, far) {
      const d = camera.position.distanceTo(pos);
      return Math.max(0, Math.min(1, 1 - (d - near) / (far - near)));
    }

    // ---------- Voice: the narrator and the player's inner voice never overlap ----------
    const sched = { otherBusyUntil: 0, lastPlayerAt: null, lastAmbientAt: null };
    // An ambient thought waits the full gap after any thought, the story's or its own.
    function ambientOk(id) {
      const last = Math.max(sched.lastPlayerAt == null ? -1e9 : sched.lastPlayerAt, sched.lastAmbientAt == null ? -1e9 : sched.lastAmbientAt);
      return STORY.voiceDecision(id, now, { otherBusyUntil: sched.otherBusyUntil, lastPlayerAt: last }) === "play" && !voiceBusy();
    }
    const waiting = [];
    const voiceLog = [];
    function lineSeconds(text) { return 0.7 + text.split(/\s+/).length * 0.42; }
    // Returns what the engine returns (playThought: false when the thought could not start now).
    function playLine(id, opts) {
      const line = STORY.LINES[id];
      // Ambient thoughts (look-at, quiet) never take the gap from the story's own thoughts: they keep their own clock.
      const ambient = !!(STORY.LOOK_AT[id] || STORY.QUIET.indexOf(id) !== -1);
      if (line.kind === "p" && ambient) sched.lastAmbientAt = now;
      else if (line.kind === "p") sched.lastPlayerAt = now;
      else sched.otherBusyUntil = now + lineSeconds(line.text);
      // Thoughts go through the engine's thought API (it also enforces the overlap rule); lines through playVoice.
      let r = false;
      if (line.kind === "p" && ctx.audio && ctx.audio.playThought) r = ctx.audio.playThought(id, line.text, opts);
      else if (ctx.audio && ctx.audio.playVoice) r = ctx.audio.playVoice(id, line.speaker || (line.kind === "n" ? "Narrator" : ""), line.text, opts);
      if (r !== false) {
        voiceLog.push(id);
        // Look-at and quiet thoughts play once per save.
        if (STORY.LOOK_AT[id] || STORY.QUIET.indexOf(id) !== -1) commit(Object.assign({}, ctx.getState(), { act1: STORY.markHeard(S, id) }));
      }
      return r;
    }
    function say(id, opts) {
      if (!STORY.LINES[id]) return;
      const d = STORY.voiceDecision(id, now, sched, opts);
      if (d === "play") playLine(id);
      else if (d === "wait") waiting.push({ id: id, since: now, opts: opts });
    }
    function sayAlternate(baseId) {
      const r = STORY.pickAlternate(S, baseId);
      commit(Object.assign({}, ctx.getState(), { act1: r.state }));
      if (r.id) say(r.id);
    }
    // ---------- More of the inner voice: things looked at, quiet stretches, game events ----------
    // Look-at: the crosshair resting on a listed thing within reach plays its thought once per save (gap permitting).
    const lookRc = new THREE.Raycaster(), lookNdc = new THREE.Vector2(0, 0);
    let lookTargets = null, lookId = null, lookDwell = 0, lookEvery = 0;
    function resolveLookTargets() {
      lookTargets = [];
      Object.keys(STORY.LOOK_AT).forEach(function (id) {
        const def = STORY.LOOK_AT[id];
        if (def.space !== "garage") return;
        def.nodes.forEach(function (n) { const o = scene.getObjectByName(n); if (o) lookTargets.push({ id: id, obj: o }); });
      });
    }
    function tickLook(dt) {
      lookEvery -= dt;
      if (lookEvery > 0) return;
      const step = 0.2; lookEvery = step;
      if (!lookTargets || !lookTargets.length) resolveLookTargets();
      camera.updateMatrixWorld();
      lookRc.setFromCamera(lookNdc, camera); lookRc.far = STORY.LOOK_DIST_M;
      const heard = S.heard || {};
      let best = null, bestD = Infinity;
      for (let i = 0; i < lookTargets.length; i++) {
        const t = lookTargets[i];
        if (heard[t.id]) continue;
        const h = lookRc.intersectObject(t.obj, true)[0];
        if (h && h.distance < bestD) { bestD = h.distance; best = t.id; }
      }
      if (best !== lookId) { lookId = best; lookDwell = 0; }
      if (!lookId) return;
      lookDwell += step;
      if (lookDwell >= STORY.LOOK_DWELL_SEC && ambientOk(lookId)) { playLine(lookId); lookId = null; lookDwell = 0; }
    }
    // Quiet: after 40 to 60 s with no voice at all, the next quiet thought.
    let lastVoiceAt = 0, quietAfter = 0;
    const quietRnd = rnd(1982);
    function voiceBusy() { return !!(ctx.audio && ctx.audio.isVoicePlaying && ctx.audio.isVoicePlaying()); }
    function tickQuiet() {
      if (voiceBusy() || now < sched.otherBusyUntil || waiting.length) lastVoiceAt = now;
      [sched.lastPlayerAt, sched.lastAmbientAt].forEach(function (t) { if (t != null && t > lastVoiceAt) lastVoiceAt = t; });
      if (!quietAfter) quietAfter = STORY.QUIET_SEC[0] + quietRnd() * (STORY.QUIET_SEC[1] - STORY.QUIET_SEC[0]);
      if (now - lastVoiceAt < quietAfter) return;
      const id = STORY.nextQuiet(S);
      quietAfter = 0;
      if (id && ambientOk(id)) playLine(id);
      else lastVoiceAt = now;
    }
    // A step's own line, then its follow-up thought a moment later (waiting its turn if a line is still playing).
    // It pairs with the step's own thought only if that one played; otherwise it takes the usual gap.
    function sayFollow(stepId) {
      const id = STORY.STEP_FOLLOW[stepId];
      if (!id) return;
      const at = now;
      after(2.2, function () {
        const paired = sched.lastPlayerAt != null && sched.lastPlayerAt >= at;
        if (STORY.voiceDecision(id, now, sched, { pair: paired }) === "play") playLine(id, { ifBlocked: "wait" });
      });
    }
    // Game events from the assembly and the dyno: { result: "ok" | "backwards" | "seat" | "tight" | "force", installed,
    // total } on epiphany:fit, { stage: "start" | "dry" | "fail" | "pass" } on epiphany:dyno. The gap thins them out.
    function eventThought(key, alt) {
      let id = STORY.EVENT_THOUGHTS[key];
      if (Array.isArray(id)) id = id[(alt || 0) % id.length];
      if (id && STORY.voiceDecision(id, now, sched) === "play" && !voiceBusy()) playLine(id);
    }
    function onFit(e) {
      const d = (e && e.detail) || {};
      if (d.result && d.result !== "ok") { eventThought("fit_" + d.result); return; }
      if (d.total && d.installed === d.total - 1) eventThought("fit_last");
      else if (d.total && d.installed === Math.floor(d.total / 2)) eventThought("fit_half");
      else eventThought("fit_ok", d.installed);
    }
    function onDyno(e) { const d = (e && e.detail) || {}; if (d.stage) eventThought("dyno_" + d.stage); }

    function tickVoice() {
      for (let i = waiting.length - 1; i >= 0; i--) {
        const w = waiting[i];
        const d = STORY.voiceDecision(w.id, now, sched, w.opts);
        if (d === "play") { waiting.splice(i, 1); playLine(w.id); }
        else if (d === "drop") waiting.splice(i, 1);
      }
    }

    // ---------- Story progress ----------
    const stepHooks = {};
    function doStep(id) {
      const r = SIM.act1Advance(ctx.getState(), id);
      if (!r.ok) return r;
      commit(r.state);
      lastProgressAt = now;
      hud("progress");
      if (stepHooks[id]) stepHooks[id]();
      if (id === "sketch_done") syncWallSchematic(true);
      sayFollow(id);
      return r;
    }
    // The shared HUD (epi-hud) owns the objective line and the prompt; story beats only report progress and close-ups.
    function hud(fn, arg) {
      const h = window.__EPIPHANY__ && window.__EPIPHANY__.hud;
      return h && h[fn] ? h[fn](arg) : undefined;
    }
    // When the HUD says the player has stalled, David voices the hint for the current objective, once per save.
    let hintArmed = true;
    function tickHint() {
      if (!hud("isStalled")) { hintArmed = true; return; }
      if (!hintArmed) return;
      hintArmed = false;
      const h = STORY.getHint(S);
      if (!h || S.flags["heard_" + h.id] || !ctx.audio.playHint) return;
      ctx.audio.playHint(h.id, h.text, {
        valid: function () { const now = STORY.getHint(S); return !!now && now.id === h.id; }, // drop it once the player has moved on
        onPlay: function () { setFlag("heard_" + h.id, true); }
      });
    }

    // ---------- Textures drawn on canvas ----------
    function canvasTex(w, h, draw) {
      const c = document.createElement("canvas");
      c.width = w; c.height = h;
      draw(c.getContext("2d"), w, h);
      const t = own(new THREE.CanvasTexture(c));
      t.colorSpace = THREE.SRGBColorSpace;
      t.anisotropy = 8;
      t.userData.canvas = c;
      return t;
    }
    function rnd(seed) { let s = seed >>> 0; return function () { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
    function mat(opts) { return own(new THREE.MeshStandardMaterial(opts)); }
    // A material from epi-shaders' act1_materials.js: { material, textures }.
    function storyMat(made) { made.textures.forEach(own); return own(made.material); }
    function mesh(geo, material, parent) {
      const m = new THREE.Mesh(own(geo), material);
      m.castShadow = true; m.receiveShadow = true;
      (parent || group).add(m);
      return m;
    }

    // ---------- Interactables ----------
    const items = [];
    function addItem(def) { items.push(def); return def; }
    function syncInteractables() {
      const list = ctx.interactables;
      for (let i = list.length - 1; i >= 0; i--) if (list[i].act1) list.splice(i, 1);
      // Outside a close-up only free-standing items are offered. Inside one, only the items that belong to it,
      // and none while a motion or an animation has the player's hands.
      const inView = station && station.dir > 0 && station.k >= 1 && !activeDrag ? station.def : null;
      if (active && !pour && (!station || inView)) {
        for (let i = 0; i < items.length; i++) {
          const it = items[i];
          if (it.station !== "any" && (it.station || null) !== inView) continue;
          if (it.when && !it.when()) continue;
          const label = typeof it.label === "function" ? it.label() : it.label;
          list.push({ id: "act1_" + it.id, act1: true, label: label, mesh: it.mesh, action: it.action, cone: it.cone, reach: it.reach, hitDistance: it.hitDistance || hitDistanceOf(it.mesh) });
        }
      }
    }
    // The shared targeting skips invisible materials, and many targets here are invisible hit boxes.
    const hitFns = new Map();
    function hitDistanceOf(m) {
      let f = hitFns.get(m);
      if (!f) { f = function (rc) { const h = rc.intersectObject(m, true)[0]; return h ? h.distance : Infinity; }; hitFns.set(m, f); }
      return f;
    }
    // Inside a close-up the story owns the camera: the target is the nearest offered item on the center ray.
    const centerRc = new THREE.Raycaster();
    const centerNdc = new THREE.Vector2(0, 0);
    function stationTarget() {
      if (!station || station.k < 1) return null;
      camera.updateMatrixWorld();
      centerRc.setFromCamera(centerNdc, camera);
      centerRc.far = 2.5;
      let best = null, bestD = Infinity;
      const list = ctx.interactables;
      for (let i = 0; i < list.length; i++) {
        if (!list[i].act1) continue;
        const d = list[i].hitDistance(centerRc);
        if (d < bestD) { bestD = d; best = list[i]; }
      }
      return best;
    }

    // ---------- Held object: follows the camera at hand level ----------
    let held = null; // { id, obj, pose: {pos:[x,y,z], rot:[x,y,z]}, k }
    const tmpM = new THREE.Matrix4();
    const tmpQ = new THREE.Quaternion();
    const tmpV = new THREE.Vector3();
    const tmpV2 = new THREE.Vector3();
    const tmpE = new THREE.Euler();
    function handTarget(pose, outPos, outQuat) {
      outPos.set(pose.pos[0], pose.pos[1], pose.pos[2]).applyMatrix4(camera.matrixWorld);
      tmpE.set(pose.rot[0], pose.rot[1], pose.rot[2]);
      outQuat.copy(camera.quaternion).multiply(tmpQ.setFromEuler(tmpE));
    }
    function syncDocReadClass() {
      const reading = !!(active && held && held.pose && held.pose.read);
      if (window.EPI_HUD && window.EPI_HUD.setReadingDoc) window.EPI_HUD.setReadingDoc(reading);
      else if (typeof document !== "undefined" && document.body) document.body.classList.toggle("epiReadingDoc", reading);
    }
    function setCloseUpClass(on) {
      if (typeof document !== "undefined" && document.body) document.body.classList.toggle("act1CloseUp", !!on);
    }
    function take(id, obj, pose) {
      if (held && held.id !== id) putDown();
      held = { id: id, obj: obj, pose: pose, k: 0, fromPos: obj.position.clone(), fromQuat: obj.quaternion.clone(), sway: 0 };
      syncDocReadClass();
      blip(520, 380, 0.05, 0.05, "triangle");
    }
    function setHeldPose(pose, dur) {
      if (!held) return;
      held.fromPose = held.pose; held.pose = pose; held.poseK = 0; held.poseDur = dur || 0.4;
      syncDocReadClass();
    }
    const rests = {}; // id -> { pos, quat } where a held thing goes when it is put down
    function setRest(id, pos, quat) { rests[id] = { pos: pos.clone(), quat: quat.clone() }; }
    function putDown(done) {
      if (!held) { syncDocReadClass(); if (done) done(); return; }
      const h = held;
      held = null;
      syncDocReadClass();
      const r = rests[h.id];
      if (!r) { if (done) done(); return; }
      const p0 = h.obj.position.clone();
      const q0 = h.obj.quaternion.clone();
      tween(0.45, function (k) {
        const e = ease(k);
        h.obj.position.lerpVectors(p0, r.pos, e);
        h.obj.position.y += Math.sin(e * Math.PI) * 0.06;
        h.obj.quaternion.slerpQuaternions(q0, r.quat, e);
      }, function () { burst(0.05, 0.05, "lowpass", 500, 0.7); if (done) done(); });
    }
    function tickHeld(dt) {
      if (!held) return;
      const h = held;
      h.k = Math.min(1, h.k + dt / 0.45);
      let pose = h.pose;
      if (h.fromPose) {
        h.poseK = Math.min(1, h.poseK + dt / h.poseDur);
        const e = ease(h.poseK);
        pose = { pos: [0, 1, 2].map(function (i) { return h.fromPose.pos[i] + (h.pose.pos[i] - h.fromPose.pos[i]) * e; }), rot: [0, 1, 2].map(function (i) { return h.fromPose.rot[i] + (h.pose.rot[i] - h.fromPose.rot[i]) * e; }) };
        if (h.poseK >= 1) h.fromPose = null;
      }
      h.sway += dt;
      const sw = { pos: [pose.pos[0] + Math.sin(h.sway * 1.3) * 0.0025, pose.pos[1] + Math.sin(h.sway * 1.9) * 0.002, pose.pos[2]], rot: pose.rot };
      handTarget(sw, tmpV, tmpQ.clone());
      const q = new THREE.Quaternion();
      handTarget(sw, tmpV, q);
      const e = ease(h.k);
      if (h.k < 1) {
        h.obj.position.lerpVectors(h.fromPos, tmpV, e);
        h.obj.position.y += Math.sin(e * Math.PI) * 0.05;
        h.obj.quaternion.slerpQuaternions(h.fromQuat, q, e);
      } else {
        h.obj.position.copy(tmpV);
        h.obj.quaternion.copy(q);
      }
    }

    // ---------- Stations: the player crouches or leans in; the mouse still looks around a little ----------
    let station = null; // { def, k, dir, lookYaw, lookPitch, savedFp }
    const camFrom = new THREE.Vector3();
    const camFromQ = new THREE.Quaternion();
    const stationCam = new THREE.PerspectiveCamera();
    function enterStation(def) {
      if (station && station.def === def) return;
      station = { def: def, k: 0, dir: 1, lookYaw: 0, lookPitch: 0, savedFp: ctx.getFp() };
      setCloseUpClass(true);
      hud("setCinematic", true);
      camFrom.copy(camera.position); camFromQ.copy(camera.quaternion);
      burst(0.18, 0.03, "lowpass", 300, 0.6);
    }
    function leaveStation() {
      if (!station || station.dir < 0) return;
      activeDrag = null;
      station.dir = -1;
      const fp = station.savedFp;
      ctx.setFp(fp.x, fp.z, fp.yaw, fp.pitch);
    }
    function cameraOverride(cam, dt) {
      if (!station) return false;
      const st = station;
      st.k = Math.max(0, Math.min(1, st.k + st.dir * dt / 0.6));
      const d = st.def;
      stationCam.position.set(d.pos[0], d.pos[1], d.pos[2]);
      stationCam.lookAt(d.look[0], d.look[1], d.look[2]);
      stationCam.rotateY(st.lookYaw); stationCam.rotateX(st.lookPitch);
      if (st.dir < 0) {
        const fp = st.savedFp;
        camFrom.set(fp.x, fp.eyeY || 1.66, fp.z);
        tmpE.set(fp.pitch, fp.yaw, 0, "YXZ");
        camFromQ.setFromEuler(tmpE);
      }
      const e = ease(st.k);
      cam.position.lerpVectors(camFrom, stationCam.position, e);
      cam.quaternion.slerpQuaternions(camFromQ, stationCam.quaternion, e);
      if (st.dir < 0 && st.k <= 0) { station = null; setCloseUpClass(false); hud("setCinematic", false); return false; }
      return true;
    }
    // Something held up to read is in focus; everything else follows the crosshair.
    function heldFocus() {
      return computeHeldFocus(held);
    }
    function focusDistance() {
      if (!station) return 2;
      const d = station.def;
      return Math.max(0.4, Math.hypot(d.pos[0] - d.look[0], d.pos[1] - d.look[1], d.pos[2] - d.look[2]));
    }

    // ---------- Input: hold (mouse button or E) and pointer movement while holding ----------
    let holding = false;
    let dragDx = 0, dragDy = 0;
    let activeDrag = null; // a motion started on one target inside a close-up; replaces the close-up's own drag
    const listeners = [];
    function listen(target, type, fn) { target.addEventListener(type, fn); listeners.push([target, type, fn]); }
    listen(window, "epiphany:fit", onFit);
    listen(window, "epiphany:dyno", onDyno);
    listen(ctx.renderer.domElement, "pointerdown", function (e) { if (e.button === 0) holding = true; });
    listen(window, "pointerup", function () { holding = false; });
    listen(window, "pointermove", function (e) {
      if (!station || !active) return;
      const mx = e.movementX || 0, my = e.movementY || 0;
      if (holding && (activeDrag || station.def.drag)) { dragDx += mx; dragDy += my; return; }
      if (document.pointerLockElement || (e.buttons & 1)) {
        station.lookYaw = Math.max(-0.5, Math.min(0.5, station.lookYaw - mx * 0.002));
        station.lookPitch = Math.max(-0.4, Math.min(0.4, station.lookPitch - my * 0.002));
      }
    });
    listen(window, "keydown", function (e) {
      if (!active) return;
      const k = e.key.toLowerCase();
      if (k === "e") {
        if (station && !e.repeat) { const t = stationTarget(); if (t) t.action(); }
        holding = true;
      }
      if (station && (k === "escape" || k === "s")) leaveStation();
    });
    listen(window, "keyup", function (e) { if (e.key.toLowerCase() === "e") holding = false; });

    // A drag is a continuous motion: pointer travel along an axis, or simply holding, moves k from 0 to 1 (or back).
    function tickDrag(dt) {
      const dg = station && station.k >= 1 ? activeDrag || station.def.drag : null;
      if (!dg) { dragDx = 0; dragDy = 0; return; }
      if (dg.when && !dg.when()) { dragDx = 0; dragDy = 0; return; }
      let dk = 0;
      if (holding) {
        const travel = dg.axis === "x" ? dragDx : -dragDy;
        dk = dg.stroke ? Math.abs(travel) / (dg.pixels || 420) : (travel * (dg.sign || 1)) / (dg.pixels || 420);
        if (Math.abs(travel) < 0.5) dk = (dg.holdDir ? dg.holdDir() : 1) * dt / (dg.holdSec || 2.2);
      }
      const dir = holding ? Math.sign(dg.axis === "x" ? dragDx : -dragDy) : 0;
      dragDx = 0; dragDy = 0;
      const k0 = dg.get();
      const k1 = Math.max(0, Math.min(dg.max ? dg.max() : 1, k0 + dk));
      if (k1 !== k0) dg.set(k1, k1 - k0, dt, dir);
      else if (dg.idle) dg.idle();
    }

    // =====================================================================
    // Props
    // =====================================================================

    // ----- Pay stub and keys on the bench, locker box on the floor -----
    const stubTex = canvasTex(1024, 432, function (g, w, h) {
      g.fillStyle = "#dcd6c8"; g.fillRect(0, 0, w, h);
      const r = rnd(7);
      for (let i = 0; i < 1200; i++) { g.fillStyle = "rgba(70,62,48," + (0.02 + r() * 0.055) + ")"; g.fillRect(r() * w, r() * h, 2, 2); }
      g.strokeStyle = "rgba(22,34,48,0.18)"; g.lineWidth = 3; g.strokeRect(10, 10, w - 20, h - 20);
      g.fillStyle = "#142131"; g.fillRect(0, 0, w, 66);
      g.fillStyle = "#ede9df"; g.font = "700 35px Georgia, serif"; g.fillText("HALVORSEN STAMPING, INC.", 28, 45);
      g.font = "700 20px Arial, sans-serif"; g.fillText("EARNINGS STATEMENT", 748, 43);
      g.fillStyle = "#101722"; g.font = "700 23px 'Courier New', monospace";
      g.fillText("EMPLOYEE   PRESS LINE 4, ASSEMBLER II", 28, 108);
      g.fillText("PAY PERIOD ENDING   FRIDAY, OCT 17", 28, 140);
      g.fillText("STATUS     SEPARATED: REDUCTION IN FORCE", 28, 172);
      g.strokeStyle = "#36404d"; g.lineWidth = 2.5; g.beginPath(); g.moveTo(28, 196); g.lineTo(w - 28, 196); g.stroke();
      g.fillText("REGULAR 80.0 HRS", 28, 232); g.fillText("2,160.00", 512, 232);
      g.fillText("ACCRUED VACATION PAYOUT", 28, 264); g.fillText("  961.40", 512, 264);
      g.fillText("TAXES AND DEDUCTIONS", 28, 296); g.fillText(" -721.40", 512, 296);
      g.beginPath(); g.moveTo(28, 316); g.lineTo(w - 28, 316); g.stroke();
      g.fillStyle = "#0b121c"; g.font = "800 44px 'Courier New', monospace"; g.fillText("NET PAY   $2,400.00", 28, 370);
      g.font = "800 32px Arial, sans-serif"; g.fillStyle = "#8a1212";
      g.save(); g.translate(814, 296); g.rotate(-0.11); g.strokeStyle = "#8a1212"; g.lineWidth = 5; g.strokeRect(-118, -36, 236, 62); g.lineWidth = 2; g.strokeRect(-112, -30, 224, 50); g.fillText("FINAL CHECK", -104, 8); g.restore();
      g.fillStyle = "#2d343e"; g.font = "600 17px Arial, sans-serif"; g.fillText("Thank you for 14 years of service.", 28, 410);
    });
    // Check-stock paper keeps a slight curl from the envelope: the long edges lift a few millimeters.
    const stubGeo = new THREE.PlaneGeometry(0.216, 0.091, 16, 4);
    (function () { const a = stubGeo.attributes.position; for (let i = 0; i < a.count; i++) { const u = a.getX(i) / 0.108, v = a.getY(i) / 0.0455; a.setZ(i, 0.003 * u * u + 0.0015 * v * v); } stubGeo.computeVertexNormals(); })();
    const stub = mesh(stubGeo, mat({ map: stubTex, color: 0xe6e1d5, roughness: 0.94, metalness: 0.0, envMapIntensity: 0.16, side: THREE.DoubleSide }));
    stub.name = "act1_pay_stub"; // a look-at target (STORY.LOOK_AT)
    stub.rotation.set(-Math.PI / 2, 0, P.stubYaw);
    stub.position.copy(V(P.stub));
    setRest("stub", stub.position, stub.quaternion);
    const STUB_READ = { pos: [0.02, -0.04, -0.32], rot: [-0.24, 0.08, -0.03], read: true };

    const keyGroup = new THREE.Group();
    group.add(keyGroup);
    // Molded 90s automotive ABS key fob: rounded pebble body, eyelet loop, recessed rubber buttons, split ring, and cut nickel key.
    const fobGrainTex = canvasTex(128, 128, function (g, w, h) {
      g.fillStyle = "#1b1d21"; g.fillRect(0, 0, w, h);
      const r = rnd(61);
      for (let i = 0; i < 4000; i++) {
        const v = 23 + Math.floor(r() * 10);
        g.fillStyle = "rgb(" + v + "," + (v + 1) + "," + (v + 3) + ")";
        g.fillRect(r() * w, r() * h, 1.5, 1.5);
      }
    });
    fobGrainTex.wrapS = fobGrainTex.wrapT = THREE.RepeatWrapping;
    fobGrainTex.repeat.set(140, 140);
    const fobShellMat = mat({ color: 0xffffff, map: fobGrainTex, roughness: 0.62, metalness: 0.05, envMapIntensity: 0.45 });
    const fobShape = new THREE.Shape();
    fobShape.moveTo(-0.011, -0.024);
    fobShape.quadraticCurveTo(0, -0.032, 0.011, -0.024);
    fobShape.bezierCurveTo(0.0175, -0.018, 0.0185, 0.014, 0.014, 0.024);
    fobShape.quadraticCurveTo(0, 0.031, -0.014, 0.024);
    fobShape.bezierCurveTo(-0.0185, 0.014, -0.0175, -0.018, -0.011, -0.024);
    // Molded keyring eyelet hole at the tapered end (-Z after rotation).
    const fobHole = new THREE.Path();
    fobHole.absarc(0, -0.0235, 0.0034, 0, Math.PI * 2, true);
    fobShape.holes.push(fobHole);
    const fobGeo = new THREE.ExtrudeGeometry(fobShape, { depth: 0.0056, bevelEnabled: true, bevelThickness: 0.0034, bevelSize: 0.003, bevelSegments: 4, curveSegments: 16 });
    fobGeo.rotateX(Math.PI / 2);
    fobGeo.translate(0, 0.009, 0);
    const fobBody = mesh(fobGeo, fobShellMat, keyGroup);
    // Subtle clamshell parting groove around the perimeter waist.
    const seamGeo = new THREE.ExtrudeGeometry(fobShape, { depth: 0.0008, bevelEnabled: false, curveSegments: 16 });
    seamGeo.rotateX(Math.PI / 2);
    seamGeo.scale(1.015, 1, 1.015);
    seamGeo.translate(0, 0.0064, 0);
    mesh(seamGeo, mat({ color: 0x0b0c0e, roughness: 0.85 }), keyGroup);
    // Recessed button bezel dish on the top face.
    const dishShape = new THREE.Shape();
    dishShape.moveTo(-0.011, -0.014);
    dishShape.quadraticCurveTo(0, -0.017, 0.011, -0.014);
    dishShape.quadraticCurveTo(0.0135, 0.005, 0.0105, 0.020);
    dishShape.quadraticCurveTo(0, 0.0235, -0.0105, 0.020);
    dishShape.quadraticCurveTo(-0.0135, 0.005, -0.011, -0.014);
    const dishGeo = new THREE.ExtrudeGeometry(dishShape, { depth: 0.0008, bevelEnabled: true, bevelThickness: 0.0005, bevelSize: 0.0006, bevelSegments: 2, curveSegments: 12 });
    dishGeo.rotateX(Math.PI / 2);
    dishGeo.translate(0, 0.0124, 0);
    mesh(dishGeo, mat({ color: 0x101114, roughness: 0.78, metalness: 0.02 }), keyGroup);
    // Three molded matte-rubber buttons with pad-printed icons.
    function fobBtnTex(bg, draw) {
      return canvasTex(192, 128, function (g, w, h) {
        g.fillStyle = bg; g.fillRect(0, 0, w, h);
        g.strokeStyle = "#bcc2ca"; g.fillStyle = "#bcc2ca"; g.lineWidth = 7; g.lineCap = "round"; g.lineJoin = "round";
        draw(g, w, h);
      });
    }
    function pillGeo(rw, rh, d) {
      const s = new THREE.Shape(), r = Math.min(rw, rh) * 0.45;
      s.moveTo(-rw / 2 + r, -rh / 2); s.lineTo(rw / 2 - r, -rh / 2); s.quadraticCurveTo(rw / 2, -rh / 2, rw / 2, -rh / 2 + r);
      s.lineTo(rw / 2, rh / 2 - r); s.quadraticCurveTo(rw / 2, rh / 2, rw / 2 - r, rh / 2);
      s.lineTo(-rw / 2 + r, rh / 2); s.quadraticCurveTo(-rw / 2, rh / 2, -rw / 2, rh / 2 - r);
      s.lineTo(-rw / 2, -rh / 2 + r); s.quadraticCurveTo(-rw / 2, -rh / 2, -rw / 2 + r, -rh / 2);
      const g = new THREE.ExtrudeGeometry(s, { depth: d, bevelEnabled: true, bevelThickness: 0.0007, bevelSize: 0.0007, bevelSegments: 2, curveSegments: 8 });
      const pos = g.attributes.position, uv = g.attributes.uv;
      for (let i = 0; i < pos.count; i++) {
        uv.setXY(i, (pos.getX(i) / rw) + 0.5, 1 - ((pos.getY(i) / rh) + 0.5));
      }
      uv.needsUpdate = true;
      g.rotateX(Math.PI / 2);
      return g;
    }
    const lockTex = fobBtnTex("#25282e", function (g, w, h) {
      g.beginPath(); g.arc(w / 2, h * 0.43, 18, Math.PI, 0); g.stroke();
      g.fillRect(w / 2 - 24, h * 0.44, 48, 36);
    });
    const unlockTex = fobBtnTex("#25282e", function (g, w, h) {
      g.beginPath(); g.arc(w / 2 + 8, h * 0.40, 18, Math.PI * 1.15, Math.PI * 1.95); g.stroke();
      g.fillRect(w / 2 - 24, h * 0.46, 48, 34);
    });
    const panicTex = fobBtnTex("#5e2220", function (g, w, h) {
      g.strokeStyle = "#e2c8c4"; g.fillStyle = "#e2c8c4";
      g.beginPath(); g.moveTo(w / 2 - 22, h * 0.53); g.lineTo(w / 2 + 12, h * 0.34); g.lineTo(w / 2 + 12, h * 0.72); g.closePath(); g.fill();
      g.beginPath(); g.arc(w / 2 + 22, h * 0.53, 14, -0.7, 0.7); g.stroke();
    });
    const btnSpecs = [
      { z: -0.007, rw: 0.0155, rh: 0.0095, tex: lockTex, start: true },
      { z: 0.0055, rw: 0.0155, rh: 0.0095, tex: unlockTex, start: false },
      { z: 0.0165, rw: 0.0115, rh: 0.0072, tex: panicTex, start: false }
    ];
    btnSpecs.forEach(function (sp) {
      const m = sp.start
        ? mat({ color: 0xffffff, map: sp.tex, roughness: 0.78, metalness: 0.0, emissive: 0x00ff66, emissiveIntensity: 0 })
        : mat({ color: 0xffffff, map: sp.tex, roughness: 0.78, metalness: 0.0 });
      const b = mesh(pillGeo(sp.rw, sp.rh, 0.0014), m, keyGroup);
      b.position.set(0, 0.0135, sp.z);
      b.castShadow = false;
      if (sp.start) { keyGroup.userData.startBtn = b; keyGroup.userData.startBtnY = 0.0135; }
    });
    // Tiny recessed status LED lens above the top button.
    const fobLedMat = mat({ color: 0x203a24, roughness: 0.25, metalness: 0.1, emissive: 0x22ff66, emissiveIntensity: 0 });
    const fobLed = mesh(new THREE.CylinderGeometry(0.0013, 0.0013, 0.001, 12), fobLedMat, keyGroup);
    fobLed.position.set(0, 0.0128, -0.0145); fobLed.castShadow = false;
    keyGroup.userData.led = fobLed;
    // Double-coil brushed-steel split keyring looped through the fob eyelet.
    const ringMat = mat({ color: 0x767c84, metalness: 0.72, roughness: 0.45, envMapIntensity: 0.30 });
    [-0.0009, 0.0009].forEach(function (dy, idx) {
      const coil = mesh(new THREE.TorusGeometry(0.0115, 0.00105, 8, 28), ringMat, keyGroup);
      coil.rotation.set(Math.PI / 2 + (idx ? 0.04 : -0.04), 0, idx * 0.15);
      coil.position.set(0, 0.0046 + dy, -0.0365);
    });
    // Authentic 90s ignition key: molded black plastic bow + brushed nickel blade with milled keyway and bitting cuts.
    const ignKey = new THREE.Group(); keyGroup.add(ignKey);
    ignKey.position.set(0.003, 0.0042, -0.049); ignKey.rotation.y = 0.42;
    const bowShape = new THREE.Shape();
    bowShape.moveTo(-0.006, 0.002);
    bowShape.lineTo(-0.0125, -0.006);
    bowShape.quadraticCurveTo(-0.0135, -0.019, -0.007, -0.024);
    bowShape.lineTo(0.007, -0.024);
    bowShape.quadraticCurveTo(0.0135, -0.019, 0.0125, -0.006);
    bowShape.lineTo(0.006, 0.002);
    bowShape.closePath();
    const bowHole = new THREE.Path();
    bowHole.absarc(0, -0.0045, 0.003, 0, Math.PI * 2, true);
    bowShape.holes.push(bowHole);
    const bowGeo = new THREE.ExtrudeGeometry(bowShape, { depth: 0.0034, bevelEnabled: true, bevelThickness: 0.0014, bevelSize: 0.0012, bevelSegments: 3, curveSegments: 10 });
    bowGeo.rotateX(Math.PI / 2);
    bowGeo.translate(0, 0.0017, 0);
    mesh(bowGeo, fobShellMat, ignKey);
    const bladeTex = canvasTex(64, 128, function (g, w, h) {
      g.fillStyle = "#838991"; g.fillRect(0, 0, w, h);
      const r = rnd(73);
      for (let x = 0; x < w; x++) {
        const v = 114 + Math.floor(r() * 28);
        g.fillStyle = "rgb(" + v + "," + (v + 3) + "," + (v + 7) + ")";
        g.fillRect(x, 0, 1, h);
      }
    });
    const bladeMat = mat({ color: 0xffffff, map: bladeTex, metalness: 0.66, roughness: 0.48, envMapIntensity: 0.28 });
    const bladeShape = new THREE.Shape();
    // 48 mm ignition key blade extending along -Z with stepped automotive bitting tooth cuts on the edge and a chamfered tip.
    bladeShape.moveTo(-0.0042, -0.023);
    bladeShape.lineTo(-0.0042, -0.068);
    bladeShape.lineTo(-0.0012, -0.0725);
    bladeShape.lineTo(0.0015, -0.0725);
    bladeShape.lineTo(0.0042, -0.0685);
    bladeShape.lineTo(0.0042, -0.064);
    bladeShape.lineTo(0.0018, -0.0615);
    bladeShape.lineTo(0.0040, -0.0585);
    bladeShape.lineTo(0.0040, -0.0555);
    bladeShape.lineTo(0.0014, -0.0525);
    bladeShape.lineTo(0.0038, -0.0495);
    bladeShape.lineTo(0.0022, -0.0465);
    bladeShape.lineTo(0.0042, -0.0435);
    bladeShape.lineTo(0.0016, -0.0405);
    bladeShape.lineTo(0.0042, -0.0370);
    bladeShape.lineTo(0.0042, -0.023);
    bladeShape.closePath();
    const bladeGeo = new THREE.ExtrudeGeometry(bladeShape, { depth: 0.0019, bevelEnabled: true, bevelThickness: 0.00025, bevelSize: 0.0002, bevelSegments: 1 });
    bladeGeo.rotateX(Math.PI / 2);
    bladeGeo.translate(0, 0.00095, 0);
    mesh(bladeGeo, bladeMat, ignKey);
    // Longitudinal milled keyway flute along both sides of the blade.
    const fluteMat = mat({ color: 0x3b3f45, metalness: 0.70, roughness: 0.54, envMapIntensity: 0.24 });
    [-0.0011, 0.0011].forEach(function (fy) {
      const fl = mesh(new THREE.BoxGeometry(0.0018, 0.0003, 0.042), fluteMat, ignKey);
      fl.position.set(-0.001, fy, -0.046); fl.castShadow = false;
    });
    keyGroup.position.copy(V(P.fob)); keyGroup.rotation.y = 1.22;
    setRest("fob", keyGroup.position, keyGroup.quaternion);
    const FOB_HOLD = { pos: [0.18, -0.15, -0.44], rot: [0.78, 0.28, 0.08] };

    const boxTex = canvasTex(256, 256, function (g, w, h) {
      g.fillStyle = "#a98556"; g.fillRect(0, 0, w, h);
      const r = rnd(3);
      for (let y = 0; y < h; y += 3) { g.fillStyle = "rgba(60,40,20," + (0.04 + r() * 0.05) + ")"; g.fillRect(0, y, w, 1); }
      g.fillStyle = "rgba(30,20,10,0.75)"; g.font = "700 30px Arial"; g.fillText("LOCKER 212", 34, 140);
    });
    const boxMat = mat({ map: boxTex, roughness: 0.92 });
    const locker = new THREE.Group(); group.add(locker);
    [[0, 0.125, -0.15, 0.4, 0.25, 0.008], [0, 0.125, 0.15, 0.4, 0.25, 0.008], [-0.2, 0.125, 0, 0.008, 0.25, 0.3], [0.2, 0.125, 0, 0.008, 0.25, 0.3], [0, 0.004, 0, 0.4, 0.008, 0.3]].forEach(function (b) {
      const m = mesh(new THREE.BoxGeometry(b[3], b[4], b[5]), boxMat, locker); m.position.set(b[0], b[1], b[2]);
    });
    const hat = mesh(new THREE.SphereGeometry(0.11, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), mat({ color: 0xd9c23a, roughness: 0.45 }), locker);
    hat.scale.set(1, 0.85, 1.2); hat.position.set(-0.05, 0.16, 0.0);
    const brim = mesh(new THREE.CylinderGeometry(0.135, 0.135, 0.008, 24), hat.material, locker);
    brim.scale.set(1, 1, 1.25); brim.position.set(-0.05, 0.162, 0.02);
    const thermos = mesh(new THREE.CylinderGeometry(0.038, 0.038, 0.27, 20), mat({ color: 0x2c4a3a, metalness: 0.6, roughness: 0.4 }), locker);
    thermos.position.set(0.12, 0.15, -0.05); thermos.rotation.z = 0.5;
    locker.position.copy(V(P.lockerBox)); locker.rotation.y = 0.3;

    // ----- Cardboard under the engine, with the stain -----
    const cardTex = canvasTex(1024, 704, function (g, w, h) {
      g.fillStyle = "#8f7654"; g.fillRect(0, 0, w, h);
      const r = rnd(11);
      for (let x = 0; x < w; x += 6) { g.fillStyle = "rgba(70,48,22," + (0.05 + r() * 0.07) + ")"; g.fillRect(x, 0, 2, h); }
      for (let i = 0; i < 2400; i++) { g.fillStyle = "rgba(" + (r() > 0.5 ? "255,235,200" : "50,30,10") + "," + r() * 0.06 + ")"; g.fillRect(r() * w, r() * h, 3, 3); }
      g.strokeStyle = "rgba(60,40,20,0.55)"; g.lineWidth = 5; g.beginPath(); g.moveTo(0, h * 0.5); g.lineTo(w, h * 0.5); g.stroke();
      g.strokeStyle = "rgba(60,40,20,0.3)"; g.lineWidth = 3; g.beginPath(); g.moveTo(w * 0.33, 0); g.lineTo(w * 0.33, h); g.stroke();
      for (let i = 0; i < 7; i++) { const x = r() * w, y = r() * h, rad = 20 + r() * 60; const gr = g.createRadialGradient(x, y, 0, x, y, rad); gr.addColorStop(0, "rgba(25,18,10,0.45)"); gr.addColorStop(1, "rgba(25,18,10,0)"); g.fillStyle = gr; g.fillRect(x - rad, y - rad, rad * 2, rad * 2); }
      g.fillStyle = "rgba(20,20,20,0.6)"; g.font = "700 46px Arial"; g.save(); g.translate(700, 560); g.rotate(-0.05); g.fillText("THIS SIDE UP", 0, 0); g.restore();
    });
    const cardboard = new THREE.Group(); group.add(cardboard);
    const cardSheet = mesh(new THREE.BoxGeometry(P.cardboardSize[0], 0.005, P.cardboardSize[1]), mat({ map: cardTex, roughness: 0.95 }), cardboard);
    cardSheet.castShadow = false;
    cardboard.position.copy(V(P.cardboard)); cardboard.rotation.y = 0.06;
    let cardK = 0;

    // The stain is a canvas that only ever grows: each drop adds wet coolant where it lands.
    const STAIN_PX = 512;
    const stainSize = 0.56;
    const stainTex = canvasTex(STAIN_PX, STAIN_PX, function (g) { g.clearRect(0, 0, STAIN_PX, STAIN_PX); });
    const stainCanvas = stainTex.userData.canvas;
    const stainCtx = stainCanvas.getContext("2d");
    const glowTex = canvasTex(STAIN_PX, STAIN_PX, function (g) { g.clearRect(0, 0, STAIN_PX, STAIN_PX); });
    const glowCtx = glowTex.userData.canvas.getContext("2d");
    function stainBlob(u, v, radPx, wet) {
      const r = rnd(Math.floor(u * 977 + v * 131 + radPx * 7));
      const x = u * STAIN_PX, y = v * STAIN_PX;
      for (let i = 0; i < 9; i++) {
        const a = r() * Math.PI * 2, d = r() * radPx * 0.45, rr = radPx * (0.45 + r() * 0.55);
        const cx = x + Math.cos(a) * d, cy = y + Math.sin(a) * d;
        const gr = stainCtx.createRadialGradient(cx, cy, 0, cx, cy, rr);
        // Coolant soaked into cardboard mostly darkens the brown; the dye's green shows in the drop and under UV.
        gr.addColorStop(0, "rgba(28,26,14," + (0.5 * wet) + ")");
        gr.addColorStop(0.75, "rgba(30,28,15," + (0.4 * wet) + ")");
        gr.addColorStop(0.93, "rgba(20,18,10," + (0.52 * wet * 1.15) + ")");
        gr.addColorStop(1, "rgba(20,18,10,0)");
        stainCtx.fillStyle = gr; stainCtx.beginPath(); stainCtx.arc(cx, cy, rr, 0, Math.PI * 2); stainCtx.fill();
        const gg = glowCtx.createRadialGradient(cx, cy, 0, cx, cy, rr);
        // Dye concentrates where the stain dries last, so the rim glows brighter than the body.
        gg.addColorStop(0, "rgba(255,255,255," + (0.32 * wet) + ")"); gg.addColorStop(0.8, "rgba(255,255,255," + (0.3 * wet) + ")");
        gg.addColorStop(0.93, "rgba(255,255,255," + (0.75 * wet) + ")"); gg.addColorStop(1, "rgba(255,255,255,0)");
        glowCtx.fillStyle = gg; glowCtx.beginPath(); glowCtx.arc(cx, cy, rr, 0, Math.PI * 2); glowCtx.fill();
      }
      // Cardboard soaks coolant up: keep alpha under the wet-stain material's pooled-liquid threshold (0.6),
      // or the overlapping blobs turn into a mirror-glossy puddle.
      const x0 = Math.max(0, Math.floor(x - radPx * 1.5)), y0 = Math.max(0, Math.floor(y - radPx * 1.5));
      const w = Math.min(STAIN_PX, Math.ceil(x + radPx * 1.5)) - x0, h = Math.min(STAIN_PX, Math.ceil(y + radPx * 1.5)) - y0;
      if (w > 0 && h > 0) {
        const img = stainCtx.getImageData(x0, y0, w, h), px = img.data;
        for (let i = 3; i < px.length; i += 4) if (px[i] > 140) px[i] = 140;
        stainCtx.putImageData(img, x0, y0);
      }
      stainTex.needsUpdate = true; glowTex.needsUpdate = true;
    }
    const stainMat = own(window.EPIPHANY_ACT1_MATERIALS.createWetStainMaterial(THREE, { map: stainTex }));
    const stain = new THREE.Mesh(own(new THREE.PlaneGeometry(stainSize, stainSize)), stainMat);
    stain.rotation.x = -Math.PI / 2;
    stain.receiveShadow = true;
    cardboard.add(stain);
    // The stain plane sits where the drip lands before the cardboard is moved.
    const dripLocal0 = new THREE.Vector3(P.drip[0], 0, P.drip[2]);
    cardboard.updateMatrixWorld(true);
    cardboard.worldToLocal(dripLocal0);
    stain.position.set(dripLocal0.x + 0.05, 0.0032, dripLocal0.z - 0.03);
    function stainUvAtWorld(x, z) {
      tmpV.set(x, 0, z); cardboard.worldToLocal(tmpV);
      return { u: (tmpV.x - stain.position.x) / stainSize + 0.5, v: (tmpV.z - stain.position.z) / stainSize + 0.5 };
    }
    // Overnight's worth of drips, already soaked in.
    (function () { const uv = stainUvAtWorld(P.drip[0], P.drip[2]); stainBlob(uv.u, uv.v, 78, 1); stainBlob(uv.u + 0.05, uv.v - 0.04, 40, 0.8); stainBlob(uv.u - 0.09, uv.v + 0.07, 16, 0.9); })();

    // ----- The drip: a glossy emerald ethylene-glycol droplet forms at the underside housing drip point, falls every ~2.2 s, and ripples the cardboard puddle -----
    const coolantMat = own(new THREE.MeshPhysicalMaterial({
      name: "act1_coolant_droplet",
      color: 0x166830,
      roughness: 0.03,
      metalness: 0.02,
      transmission: 0,
      clearcoat: 1.0,
      clearcoatRoughness: 0.015,
      emissive: 0x021207,
      emissiveIntensity: 0.04,
      envMapIntensity: 1.15
    }));
    const dropProfile = [
      [0.0001, -0.0098],
      [0.0052, -0.0088],
      [0.0086, -0.0052],
      [0.0088, -0.0008],
      [0.0064, 0.0044],
      [0.0032, 0.0092],
      [0.0010, 0.0136],
      [0.0001, 0.0150]
    ].map(function (pt) { return new THREE.Vector2(pt[0], pt[1]); });
    const drop = mesh(new THREE.LatheGeometry(dropProfile, 16), coolantMat);
    drop.name = "act1_coolant_drop";
    drop.castShadow = false;
    drop.receiveShadow = false;
    const dripSourceBead = mesh(new THREE.SphereGeometry(0.0052, 12, 10), coolantMat);
    dripSourceBead.name = "act1_coolant_drip_source";
    dripSourceBead.scale.set(1.15, 0.62, 1.15);
    dripSourceBead.position.set(P.drip[0], P.drip[1] + 0.001, P.drip[2]);
    dripSourceBead.castShadow = false;
    dripSourceBead.receiveShadow = false;
    const puddleAlphaTex = canvasTex(128, 128, function (g, w, h) {
      g.clearRect(0, 0, w, h);
      const r = rnd(409);
      // Organic slightly irregular wet meniscus tapering softly into the soaked cardboard stain.
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2 + r() * 0.6;
        const dist = i === 0 ? 0 : (6 + r() * 14);
        const rad = i === 0 ? 48 : (22 + r() * 18);
        const cx = w * 0.5 + Math.cos(a) * dist;
        const cy = h * 0.5 + Math.sin(a) * dist;
        const gr = g.createRadialGradient(cx, cy, rad * 0.15, cx, cy, rad);
        gr.addColorStop(0.0, "rgba(255,255,255,0.92)");
        gr.addColorStop(0.55, "rgba(255,255,255,0.62)");
        gr.addColorStop(0.85, "rgba(255,255,255,0.18)");
        gr.addColorStop(1.0, "rgba(255,255,255,0.0)");
        g.fillStyle = gr;
        g.beginPath();
        g.arc(cx, cy, rad, 0, Math.PI * 2);
        g.fill();
      }
    });
    const puddleSheenMat = own(new THREE.MeshPhysicalMaterial({
      name: "act1_coolant_puddle_sheen",
      color: 0x0f4d22,
      emissive: 0x000000,
      emissiveIntensity: 0.0,
      roughness: 0.045,
      metalness: 0.02,
      clearcoat: 1.0,
      clearcoatRoughness: 0.02,
      envMapIntensity: 0.65,
      alphaMap: puddleAlphaTex,
      transparent: true,
      opacity: 0.72,
      depthWrite: false
    }));
    const puddleSheen = mesh(new THREE.CircleGeometry(0.072, 28), puddleSheenMat);
    puddleSheen.name = "act1_coolant_puddle_sheen";
    puddleSheen.rotation.x = -Math.PI / 2;
    puddleSheen.position.set(P.drip[0], P.cardboard[1] + 0.0041, P.drip[2]);
    puddleSheen.castShadow = false;
    puddleSheen.receiveShadow = false;
    const dripRingMat = own(new THREE.MeshPhysicalMaterial({
      name: "act1_coolant_ripple_outer",
      color: 0x2b6e3e,
      emissive: 0x000000,
      emissiveIntensity: 0.0,
      roughness: 0.04,
      clearcoat: 1.0,
      clearcoatRoughness: 0.02,
      envMapIntensity: 0.85,
      transparent: true,
      opacity: 0,
      depthWrite: false,
      side: THREE.DoubleSide
    }));
    const dripRing = mesh(new THREE.RingGeometry(0.006, 0.0115, 28), dripRingMat);
    dripRing.name = "act1_coolant_ripple_1";
    dripRing.rotation.x = -Math.PI / 2;
    dripRing.position.set(P.drip[0], P.cardboard[1] + 0.0046, P.drip[2]);
    dripRing.castShadow = false;
    dripRing.receiveShadow = false;
    dripRing.visible = false;
    const dripRing2Mat = own(new THREE.MeshPhysicalMaterial({
      name: "act1_coolant_ripple_inner",
      color: 0x3a824e,
      emissive: 0x000000,
      emissiveIntensity: 0.0,
      roughness: 0.05,
      clearcoat: 1.0,
      clearcoatRoughness: 0.02,
      envMapIntensity: 0.80,
      transparent: true,
      opacity: 0,
      depthWrite: false,
      side: THREE.DoubleSide
    }));
    const dripRing2 = mesh(new THREE.RingGeometry(0.004, 0.0085, 28), dripRing2Mat);
    dripRing2.name = "act1_coolant_ripple_2";
    dripRing2.rotation.x = -Math.PI / 2;
    dripRing2.position.set(P.drip[0], P.cardboard[1] + 0.0048, P.drip[2]);
    dripRing2.castShadow = false;
    dripRing2.receiveShadow = false;
    dripRing2.visible = false;
    const dripCatchLight = new THREE.PointLight(0xfff2e0, 0.0, 0.22, 2.0);
    dripCatchLight.position.set(P.drip[0] + 0.015, 0.088, P.drip[2] - 0.045);
    group.add(dripCatchLight);
    const splashGeo = own(new THREE.SphereGeometry(0.0021, 6, 5));
    const dripState = { phase: "swell", t: 1.65, y: P.drip[1], vy: 0, period: 2.2, landed: 0, ringT: -1 };
    const splashes = [];
    function landDrop() {
      dripState.landed++;
      dripState.ringT = 0;
      dripRing.position.set(P.drip[0], P.cardboard[1] + 0.0046, P.drip[2]);
      dripRing.scale.setScalar(0.65);
      dripRingMat.opacity = 0.36;
      dripRing.visible = true;
      dripRing2.position.set(P.drip[0], P.cardboard[1] + 0.0048, P.drip[2]);
      dripRing2.scale.setScalar(0.45);
      dripRing2Mat.opacity = 0.0;
      dripRing2.visible = true;
      const overCard = (function () { tmpV.set(P.drip[0], 0, P.drip[2]); cardboard.worldToLocal(tmpV); return Math.abs(tmpV.x) < P.cardboardSize[0] / 2 && Math.abs(tmpV.z) < P.cardboardSize[1] / 2; })();
      if (overCard) {
        const uv = stainUvAtWorld(P.drip[0], P.drip[2]);
        const grow = { r: 4 };
        const target = 9 + Math.min(26, dripState.landed * 2.2);
        tween(0.9, function (k) { const rr = 4 + (target - 4) * ease(k); if (rr - grow.r > 1.2 || k === 1) { grow.r = rr; stainBlob(uv.u, uv.v, rr, 0.55); } });
      }
      for (let i = 0; i < 4; i++) {
        const s = new THREE.Mesh(splashGeo, coolantMat);
        s.castShadow = false;
        s.receiveShadow = false;
        s.position.set(P.drip[0], P.cardboard[1] + 0.009, P.drip[2]);
        group.add(s);
        const ang = (i / 4) * Math.PI * 2 + Math.random() * 0.7;
        const spd = 0.14 + Math.random() * 0.14;
        splashes.push({ m: s, v: new THREE.Vector3(Math.cos(ang) * spd, 0.28 + Math.random() * 0.18, Math.sin(ang) * spd), t: 0 });
      }
      const g = distGain(V(P.drip), 0.6, 5.5);
      if (g > 0.01) { blip(1250, 420, 0.07, 0.07 * g, "sine"); burst(0.05, 0.03 * g, "bandpass", 2600, 2); }
      if (S.done.cardboard_out && !S.done.drop_seen && station && station.def === STATION_CROUCH && station.k >= 1) {
        doStep("drop_seen");
        after(0.35, function () { say("p_not_condensation"); });
      }
    }
    function tickDrip(dt) {
      const d = dripState;
      const inCrouch = !!(station && station.def === STATION_CROUCH && station.k > 0.25);
      const targetCatch = (!S.done.drained && inCrouch) ? 0.014 : 0.0;
      dripCatchLight.intensity += (targetCatch - dripCatchLight.intensity) * Math.min(1, dt * 6);
      if (d.ringT >= 0) {
        d.ringT += dt;
        const rk = Math.min(1, d.ringT / 1.25);
        dripRing.scale.setScalar(0.65 + ease(rk) * 4.4);
        dripRingMat.opacity = 0.36 * (1 - rk) * (1 - rk);
        const rk2 = Math.max(0, Math.min(1, (d.ringT - 0.14) / 1.05));
        dripRing2.scale.setScalar(0.45 + ease(rk2) * 3.1);
        dripRing2Mat.opacity = d.ringT >= 0.14 ? 0.24 * (1 - rk2) * (1 - rk2) : 0;
        if (rk >= 1 && rk2 >= 1) { d.ringT = -1; dripRing.visible = false; dripRing2.visible = false; }
      }
      puddleSheen.visible = !S.done.drained;
      dripSourceBead.visible = !S.done.drained;
      if (S.done.drained) {
        drop.visible = false;
        for (let i = splashes.length - 1; i >= 0; i--) {
          const s = splashes[i];
          s.t += dt; s.v.y -= 9.81 * dt; s.m.position.addScaledVector(s.v, dt);
          if (s.m.position.y < 0.008 || s.t > 0.6) { group.remove(s.m); splashes.splice(i, 1); }
        }
        return;
      }
      drop.visible = true;
      d.t += dt;
      if (d.phase === "swell") {
        const k = Math.min(1, d.t / d.period);
        const swellE = k * k * (3 - 2 * k);
        const sc = 0.36 + 0.74 * swellE;
        const stretch = 1.0 + 0.58 * Math.pow(k, 2.2);
        drop.scale.set(sc, sc * stretch, sc);
        drop.position.set(P.drip[0], P.drip[1] - 0.009 * sc * stretch, P.drip[2]);
        dripSourceBead.scale.set(1.15 - 0.18 * swellE, 0.62 + 0.25 * swellE, 1.15 - 0.18 * swellE);
        if (k >= 1) { d.phase = "fall"; d.y = drop.position.y; d.vy = -0.06; }
      } else {
        d.vy -= 9.81 * dt; d.y += d.vy * dt;
        drop.scale.set(0.92, 1.48, 0.92);
        drop.position.set(P.drip[0], d.y, P.drip[2]);
        dripSourceBead.scale.set(0.92, 0.52, 0.92);
        const floorY = P.cardboard[1] + 0.0085;
        if (d.y <= floorY) { landDrop(); d.phase = "swell"; d.t = 0; }
      }
      for (let i = splashes.length - 1; i >= 0; i--) {
        const s = splashes[i];
        s.t += dt; s.v.y -= 9.81 * dt; s.m.position.addScaledVector(s.v, dt);
        if (s.m.position.y < 0.008 || s.t > 0.6) { group.remove(s.m); splashes.splice(i, 1); }
      }
    }

    // ----- Paper towels -----
    const towelTex = canvasTex(256, 256, function (g, w, h) {
      g.fillStyle = "#f1efe9"; g.fillRect(0, 0, w, h);
      g.fillStyle = "rgba(120,120,120,0.10)";
      for (let y = 6; y < h; y += 12) for (let x = (y / 12) % 2 ? 6 : 12; x < w; x += 12) { g.beginPath(); g.arc(x, y, 2.2, 0, 7); g.fill(); }
    });
    const towelWetTex = canvasTex(256, 256, function (g, w, h) {
      g.fillStyle = "#f1efe9"; g.fillRect(0, 0, w, h);
      g.fillStyle = "rgba(120,120,120,0.10)";
      for (let y = 6; y < h; y += 12) for (let x = (y / 12) % 2 ? 6 : 12; x < w; x += 12) { g.beginPath(); g.arc(x, y, 2.2, 0, 7); g.fill(); }
    });
    const towelWetCtx = towelWetTex.userData.canvas.getContext("2d");
    const roll = new THREE.Group(); group.add(roll);
    const rollBody = mesh(new THREE.CylinderGeometry(0.062, 0.062, 0.28, 32, 1, true), storyMat(window.EPIPHANY_ACT1_MATERIALS.createPaperTowelMaterial(THREE, { map: towelTex, widthM: 0.39, heightM: 0.28 })), roll);
    rollBody.material.map.wrapS = THREE.RepeatWrapping; rollBody.position.y = 0.14;
    const rollEnd = mesh(new THREE.RingGeometry(0.02, 0.062, 32), storyMat(window.EPIPHANY_ACT1_MATERIALS.createPaperTowelMaterial(THREE, { widthM: 0.12, heightM: 0.12 })), roll);
    rollEnd.rotation.x = -Math.PI / 2; rollEnd.position.y = 0.28;
    const rollCore = mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.281, 20, 1, true), mat({ color: 0x9a7a4e, roughness: 0.9, side: THREE.DoubleSide }), roll);
    rollCore.position.y = 0.14;
    roll.position.copy(V(P.towelRoll));
    // The loose tail of the roll; pulling it out makes the sheet that is torn off.
    const sheetGeo = new THREE.PlaneGeometry(0.26, 0.28, 12, 12);
    const sheetMat = storyMat(window.EPIPHANY_ACT1_MATERIALS.createPaperTowelMaterial(THREE, { map: towelWetTex, widthM: 0.26, heightM: 0.28 }));
    sheetMat.polygonOffset = true;
    sheetMat.polygonOffsetFactor = -1;
    sheetMat.polygonOffsetUnits = -1;
    const sheet = mesh(sheetGeo, sheetMat);
    sheet.castShadow = false;
    const sheetBase = sheetGeo.attributes.position.array.slice();
    function rumple(amount) {
      // Strictly non-negative layered creases so a discarded towel rests cleanly on top of the cardboard with zero slicing.
      const a = sheetGeo.attributes.position; const r = rnd(5);
      for (let i = 0; i < a.count; i++) {
        const x = sheetBase[i * 3], y = sheetBase[i * 3 + 1];
        const nx = x / 0.13, ny = y / 0.14;
        const rad = Math.min(1, Math.hypot(nx, ny));
        const dome = (1 - rad * rad) * 0.55;
        const fold = 0.5 + 0.5 * Math.sin(nx * 4.3 + ny * 2.1) * Math.cos(ny * 3.7 - nx * 1.9);
        const crinkle = r() * 0.25;
        const lift = Math.max(0, (dome + fold * 0.35 + crinkle) * amount * 0.72);
        a.setZ(i, sheetBase[i * 3 + 2] + lift);
      }
      a.needsUpdate = true; sheetGeo.computeVertexNormals();
    }
    function tailPose(len) {
      sheet.scale.set(len / 0.26, 1, 1);
      sheet.position.set(P.towelRoll[0] + 0.062 + len / 2 * 0.2, P.towelRoll[1] + 0.14, P.towelRoll[2] + len / 2);
      sheet.rotation.set(0, -Math.PI / 2 + 0.2, 0);
    }
    tailPose(0.05);
    setRest("towel", new THREE.Vector3(P.cardboard[0] + 0.3, P.cardboard[1] + 0.009, P.cardboard[2] - P.cardboardSlide - 0.3), new THREE.Quaternion().setFromEuler(new THREE.Euler(-Math.PI / 2, 0, 0.4)));
    const TOWEL_HOLD = { pos: [0.21, -0.2, -0.5], rot: [-1.05, -0.3, 0.2] };
    const TOWEL_SHOW = { pos: [0.03, -0.04, -0.46], rot: [-0.12, 0.05, 0.04], read: true };
    let towelState = "roll"; // roll | held | dabbing | shown | down

    // ----- UV dye bottle, coolant jug, UV flashlight -----
    function labelTex(bg, fg, lines, accent) {
      return canvasTex(512, 256, function (g, w, h) {
        g.fillStyle = bg; g.fillRect(0, 0, w, h);
        g.fillStyle = accent; g.fillRect(0, 0, w, 54); g.fillRect(0, h - 26, w, 26);
        g.fillStyle = fg; g.textAlign = "center";
        g.font = "800 52px Arial"; g.fillText(lines[0], w / 2, 118);
        g.font = "700 30px Arial"; g.fillText(lines[1], w / 2, 162);
        g.font = "400 20px Arial"; g.fillText(lines[2], w / 2, 200);
      });
    }
    function bottle(profile, bodyMat, capMat, labelMap, labelY, labelH) {
      const g = new THREE.Group();
      const pts = profile.map(function (p) { return new THREE.Vector2(p[0], p[1]); });
      mesh(new THREE.LatheGeometry(pts, 28), bodyMat, g);
      const top = profile[profile.length - 1];
      const cap = mesh(new THREE.CylinderGeometry(top[0] + 0.003, top[0] + 0.003, 0.016, 20), capMat, g);
      cap.position.y = top[1] + 0.006;
      g.userData.cap = cap; g.userData.capHome = cap.position.clone(); g.userData.neck = top[1];
      if (labelMap) {
        const r = profile[2][0] + 0.0006;
        const lab = mesh(new THREE.CylinderGeometry(r, r, labelH, 28, 1, true, -1.2, 2.4), mat({ map: labelMap, roughness: 0.55 }), g);
        lab.position.y = labelY; lab.castShadow = false;
      }
      group.add(g);
      return g;
    }
    const dye = bottle([[0, 0], [0.022, 0], [0.024, 0.004], [0.024, 0.085], [0.011, 0.105], [0.0095, 0.125]], mat({ color: 0x1d1d1f, roughness: 0.35 }), mat({ color: 0xd8d23a, roughness: 0.5 }), labelTex("#101014", "#e8ff4a", ["TRACEGLO", "UV COOLANT DYE", "1 fl oz treats 4 gal"], "#7a2bd6"), 0.046, 0.06);
    dye.position.copy(V(P.dyeRest));
    setRest("dye", dye.position, dye.quaternion);
    const jug = new THREE.Group(); group.add(jug);
    (function () {
      const body = mat({ color: 0xe9e7df, roughness: 0.48 });
      const b = mesh(new THREE.BoxGeometry(0.19, 0.2, 0.115, 6, 6, 6), body, jug);
      const pa = b.geometry.attributes.position;
      for (let i = 0; i < pa.count; i++) { // round the box into a blow-molded jug
        const x = pa.getX(i), y = pa.getY(i), z = pa.getZ(i);
        const r = 1 - 0.1 * Math.pow(Math.abs(x) / 0.095, 4) * Math.pow(Math.abs(z) / 0.0575, 4);
        const sh = y > 0.06 ? 1 - (y - 0.06) * 3.2 : 1;
        pa.setXYZ(i, x * r * sh, y, z * r * sh);
      }
      b.geometry.computeVertexNormals(); b.position.y = 0.1;
      const sh2 = mesh(new THREE.CylinderGeometry(0.024, 0.07, 0.05, 20), body, jug); sh2.scale.z = 0.72; sh2.position.set(-0.035, 0.222, 0);
      const neck = mesh(new THREE.CylinderGeometry(0.02, 0.022, 0.03, 20), body, jug); neck.position.set(-0.035, 0.258, 0);
      const handle = mesh(new THREE.TorusGeometry(0.04, 0.011, 10, 20, Math.PI * 1.1), body, jug); handle.position.set(0.05, 0.2, 0); handle.rotation.z = -0.35;
      const cap = mesh(new THREE.CylinderGeometry(0.024, 0.024, 0.02, 20), mat({ color: 0x1a6a3a, roughness: 0.5 }), jug); cap.position.set(-0.035, 0.28, 0);
      const lab = mesh(new THREE.PlaneGeometry(0.15, 0.11), mat({ map: labelTex("#0d5c33", "#ffffff", ["NORTHLINE", "50/50 COOLANT", "Ready to use. Do not add water."], "#e0b020"), roughness: 0.55 }), jug);
      lab.position.set(0, 0.095, 0.0585); lab.castShadow = false;
      jug.userData.cap = cap; jug.userData.capHome = cap.position.clone(); jug.userData.neck = 0.27; jug.userData.neckX = -0.035;
      jug.children.forEach(function (c) { c.position.x = -c.position.x; }); jug.userData.capHome.x = 0.035; jug.userData.neckX = 0.035;
    })();
    jug.position.copy(V(P.jugRest)); jug.rotation.y = -0.4;
    setRest("jug", jug.position, jug.quaternion);
    const POUR_CARRY = { pos: [0.18, -0.2, -0.42], rot: [0, 0.2, 0] };

    const flash = new THREE.Group(); group.add(flash);
    const flashMat = mat({ color: 0x1b1b1e, metalness: 0.8, roughness: 0.42 });
    const fb = mesh(new THREE.CylinderGeometry(0.0125, 0.0125, 0.1, 20), flashMat, flash); fb.rotation.x = Math.PI / 2;
    const fh = mesh(new THREE.CylinderGeometry(0.018, 0.0135, 0.03, 20), flashMat, flash); fh.rotation.x = Math.PI / 2; fh.position.z = -0.064;
    const lensMat = mat({ color: 0x241046, emissive: 0x7b3cff, emissiveIntensity: 0, roughness: 0.2 });
    const fl = mesh(new THREE.CircleGeometry(0.0155, 20), lensMat, flash); fl.position.z = -0.0795; fl.rotation.y = Math.PI;
    const fr = mesh(new THREE.TorusGeometry(0.0128, 0.0012, 6, 20), mat({ color: 0x7a2bd6, roughness: 0.5 }), flash); fr.position.z = 0.02;
    flash.position.copy(V(P.flashRest)); flash.rotation.y = 1.1;
    setRest("flash", flash.position, flash.quaternion);
    const FLASH_HOLD = { pos: [0.15, -0.13, -0.34], rot: [0.04, 0.06, 0] };
    const uvSpot = new THREE.SpotLight(0x4a1cff, 0, 4.5, 0.36, 0.6, 1.4);
    uvSpot.castShadow = false;
    uvSpot.shadow.bias = -0.0002;
    uvSpot.shadow.normalBias = 0.025;
    uvSpot.shadow.radius = 2.5;
    scene.add(uvSpot); scene.add(uvSpot.target);
    let uvOn = false;

    // ----- Reservoir: cap, fluid level and pour stream -----
    const resCap = mesh(new THREE.CylinderGeometry(0.024, 0.024, 0.016, 20), mat({ color: 0x16161a, roughness: 0.6 }));
    resCap.position.set(P.reservoirCap[0], P.reservoirCap[1], P.reservoirCap[2]);
    const resCapHome = resCap.position.clone();
    const levelMat = own(new THREE.MeshPhysicalMaterial({ color: 0x4f8f2c, roughness: 0.15, transparent: true, opacity: 0.88, emissive: 0x1c3a0c, emissiveIntensity: 0.4 }));
    const LEVEL_H = 0.145;
    const level = mesh(new THREE.BoxGeometry(0.105, LEVEL_H, 0.125), levelMat);
    level.geometry.translate(0, LEVEL_H / 2, 0);
    level.castShadow = false;
    level.renderOrder = 1;
    level.position.set(P.reservoir[0], P.reservoirMinY + 0.018, P.reservoir[2]);
    let levelK = 0.22, dyeMix = 0;
    function applyLevel() {
      level.scale.y = 0.2 + levelK * 0.8;
      levelMat.color.setRGB(0.31 + dyeMix * 0.42, 0.56 + dyeMix * 0.3, 0.17 - dyeMix * 0.05);
      levelMat.emissiveIntensity = 0.4 + dyeMix * 0.5;
    }
    applyLevel();
    const streamMat = own(new THREE.MeshPhysicalMaterial({ color: 0xb9e23a, roughness: 0.05, transparent: true, opacity: 0.9, emissive: 0x4a6a10, emissiveIntensity: 0.5 }));
    const stream = mesh(new THREE.CylinderGeometry(0.0028, 0.0022, 1, 8, 6), streamMat);
    stream.castShadow = false; stream.visible = false;
    const streamBase = stream.geometry.attributes.position.array.slice();
    function setStream(from, toY, width, t) {
      const len = Math.max(0.002, from.y - toY);
      stream.visible = true;
      stream.position.set(from.x, from.y - len / 2, from.z);
      stream.scale.set(width, len, width);
      const a = stream.geometry.attributes.position;
      for (let i = 0; i < a.count; i++) {
        const y = streamBase[i * 3 + 1];
        a.setX(i, streamBase[i * 3] * (1 + 0.25 * Math.sin(t * 22 + y * 9)));
      }
      a.needsUpdate = true;
    }
    // Positioned cleanly above the open front-right engine bay looking straight at the translucent reservoir cap and pouring bottle.
    const RES_STATION = {
      pos: [P.reservoirCap[0] + 0.34, P.reservoirCap[1] + 0.44, P.reservoirCap[2] - 0.54],
      look: [P.reservoirCap[0], P.reservoirCap[1] + 0.02, P.reservoirCap[2] + 0.01]
    };
    let pour = null; // { who: "dye"|"jug", k, phase }

    // ----- Dial thermometer -----
    const thermo = new THREE.Group(); group.add(thermo);
    const dialTex = canvasTex(512, 512, function (g, w) {
      const c = w / 2;
      // Muted warm brushed-enamel face so the dial never blows out or blooms under the bench lamp or work light.
      const faceGrad = g.createRadialGradient(c, c, c * 0.15, c, c, c);
      faceGrad.addColorStop(0, "#b8b4a6");
      faceGrad.addColorStop(0.84, "#a6a294");
      faceGrad.addColorStop(1, "#7c786c");
      g.fillStyle = faceGrad; g.beginPath(); g.arc(c, c, c, 0, Math.PI * 2); g.fill();
      // Subtle radial metallic grain and outer track hairline.
      g.strokeStyle = "rgba(35,34,30,0.22)"; g.lineWidth = 3;
      g.beginPath(); g.arc(c, c, c * 0.92, 0, Math.PI * 2); g.stroke();
      // Color-coded operating bands along the outer scale track (cool, normal 80-95 C, overheat 100-120 C).
      function drawBand(t0, t1, color) {
        g.strokeStyle = color; g.lineWidth = 10; g.lineCap = "butt";
        g.beginPath(); g.arc(c, c, c * 0.875, dialAngle(t0) - Math.PI / 2, dialAngle(t1) - Math.PI / 2); g.stroke();
      }
      drawBand(0, 50, "rgba(44,86,124,0.45)");
      drawBand(80, 95, "rgba(182,118,22,0.55)");
      drawBand(100, 120, "rgba(168,28,24,0.68)");
      // Crisp deep-black graduation ticks and bold numerals.
      g.strokeStyle = "#0b0c0e"; g.fillStyle = "#0b0c0e"; g.textAlign = "center"; g.textBaseline = "middle";
      for (let t = 0; t <= 120; t += 2) {
        const a = dialAngle(t) - Math.PI / 2;
        const major = t % 10 === 0, five = t % 5 === 0;
        g.lineWidth = major ? 7.5 : (five ? 4.5 : 2.6);
        const r0 = c * (major ? 0.72 : (five ? 0.78 : 0.825)), r1 = c * 0.925;
        g.beginPath(); g.moveTo(c + Math.cos(a) * r0, c + Math.sin(a) * r0); g.lineTo(c + Math.cos(a) * r1, c + Math.sin(a) * r1); g.stroke();
        if (t % 20 === 0) { g.font = "800 50px Arial, sans-serif"; g.fillText(String(t), c + Math.cos(a) * c * 0.56, c + Math.sin(a) * c * 0.56); }
      }
      g.font = "800 44px Arial, sans-serif"; g.fillText("°C", c, c * 1.40);
      g.fillStyle = "#222428"; g.font = "700 21px Arial, sans-serif"; g.fillText("BIMETAL  STAINLESS", c, c * 1.62);
    });
    function dialAngle(tempC) { return (-135 + (Math.max(0, Math.min(120, tempC)) / 120) * 270) * Math.PI / 180; }
    const tMetalMat = mat({ color: 0xa4a9ae, metalness: 0.88, roughness: 0.34, envMapIntensity: 0.62 });
    const tCase = mesh(new THREE.CylinderGeometry(0.0245, 0.0245, 0.011, 32), tMetalMat, thermo);
    // Rolled stainless bezel lip so the dial face sits realistically recessed inside the housing.
    const tBezel = mesh(new THREE.TorusGeometry(0.0238, 0.0018, 10, 36), tMetalMat, thermo);
    tBezel.rotation.x = Math.PI / 2; tBezel.position.y = 0.0061; tBezel.castShadow = false;
    const tFace = mesh(new THREE.CircleGeometry(0.0226, 36), mat({ map: dialTex, roughness: 0.78, metalness: 0.04, envMapIntensity: 0.18 }), thermo);
    tFace.rotation.x = -Math.PI / 2; tFace.position.y = 0.0060; tFace.castShadow = false;
    // Tapered high-contrast signal-red needle with counterbalance tail and dark pivot hub.
    const needleShape = new THREE.Shape();
    needleShape.moveTo(-0.0013, 0.0055);
    needleShape.lineTo(-0.0011, -0.002);
    needleShape.lineTo(-0.00035, -0.0185);
    needleShape.lineTo(0.00035, -0.0185);
    needleShape.lineTo(0.0011, -0.002);
    needleShape.lineTo(0.0013, 0.0055);
    needleShape.closePath();
    const needleGeo = new THREE.ExtrudeGeometry(needleShape, { depth: 0.0007, bevelEnabled: false });
    needleGeo.rotateX(Math.PI / 2);
    const tNeedle = mesh(needleGeo, mat({ color: 0xb81212, roughness: 0.42, metalness: 0.08, envMapIntensity: 0.22 }), thermo);
    tNeedle.position.y = 0.0069; tNeedle.castShadow = false;
    const tHub = mesh(new THREE.CylinderGeometry(0.0026, 0.0028, 0.0013, 16), mat({ color: 0x1a1c1f, metalness: 0.7, roughness: 0.38 }), thermo);
    tHub.position.y = 0.0068; tHub.castShadow = false;
    // Thin clear glass lens with minimal haze so dial markings stay crisp.
    const tGlass = mesh(new THREE.CircleGeometry(0.0228, 36), own(new THREE.MeshPhysicalMaterial({ color: 0xffffff, transparent: true, opacity: 0.04, roughness: 0.05, metalness: 0.0, clearcoat: 0.5, clearcoatRoughness: 0.08, envMapIntensity: 0.28, depthWrite: false })), thermo);
    tGlass.rotation.x = -Math.PI / 2; tGlass.position.y = 0.0077; tGlass.castShadow = false;
    // Compact stainless probe stem and curved spring-clip band nested under the dial to hug the upper radiator hose.
    const tStem = mesh(new THREE.CylinderGeometry(0.0018, 0.0018, 0.068, 10), tCase.material, thermo);
    const tClip = mesh(new THREE.BoxGeometry(0.0075, 0.018, 0.0014), tCase.material, thermo);
    const tBand = mesh(new THREE.TorusGeometry(0.0145, 0.0015, 8, 20, Math.PI * 1.15), tCase.material, thermo);
    tBand.rotation.set(0, 0, Math.PI * 0.42);
    tBand.position.set(0, -0.014, 0.026);
    tBand.castShadow = false;
    thermo.rotation.x = Math.PI / 2 - 0.05; // lying on the bench, face up-ish
    thermo.position.copy(V(P.thermoRest)); thermo.rotation.set(0, 0.4, 0); thermo.position.y += 0.006;
    tStem.rotation.x = Math.PI / 2; tStem.position.set(0, -0.006, 0.044); tClip.rotation.x = Math.PI / 2; tClip.position.set(0.004, -0.005, 0.024);
    setRest("thermo", thermo.position, thermo.quaternion);
    const THERMO_HOLD = { pos: [0.13, -0.11, -0.3], rot: [1.25, 0, 0] };
    let thermoTemp = 12, thermoTarget = 12, thermoClipped = false;

    // ----- Wall clock: its hands are the game clock -----
    const clock = new THREE.Group(); group.add(clock);
    const clockTex = canvasTex(512, 512, function (g, w) {
      const c = w / 2;
      g.fillStyle = "#e5e0d2"; g.beginPath(); g.arc(c, c, c, 0, 7); g.fill();
      g.fillStyle = "#151515"; g.strokeStyle = "#151515"; g.textAlign = "center"; g.textBaseline = "middle"; g.font = "700 56px Arial";
      for (let i = 1; i <= 12; i++) { const a = i / 12 * Math.PI * 2 - Math.PI / 2; g.fillText(String(i), c + Math.cos(a) * c * 0.76, c + Math.sin(a) * c * 0.76); }
      for (let i = 0; i < 60; i++) { const a = i / 60 * Math.PI * 2; g.lineWidth = i % 5 ? 2 : 6; g.beginPath(); g.moveTo(c + Math.cos(a) * c * 0.9, c + Math.sin(a) * c * 0.9); g.lineTo(c + Math.cos(a) * c * 0.96, c + Math.sin(a) * c * 0.96); g.stroke(); }
      g.font = "400 22px Arial"; g.fillText("DUNMORE TOOL & DIE", c, c * 1.36);
    });
    mesh(new THREE.CylinderGeometry(0.155, 0.155, 0.035, 40), mat({ color: 0x23252a, roughness: 0.5 }), clock).rotation.x = Math.PI / 2;
    const cFace = mesh(new THREE.CircleGeometry(0.142, 40), mat({ map: clockTex, roughness: 0.78, envMapIntensity: 0.25 }), clock); cFace.position.z = 0.018; cFace.castShadow = false;
    const handMat = mat({ color: 0x111111, roughness: 0.5 });
    const hHour = mesh(new THREE.BoxGeometry(0.009, 0.075, 0.002), handMat, clock); hHour.geometry.translate(0, 0.03, 0); hHour.position.z = 0.021;
    const hMin = mesh(new THREE.BoxGeometry(0.006, 0.118, 0.002), handMat, clock); hMin.geometry.translate(0, 0.05, 0); hMin.position.z = 0.0235;
    const hSec = mesh(new THREE.BoxGeometry(0.002, 0.13, 0.001), mat({ color: 0xb01818, roughness: 0.5 }), clock); hSec.geometry.translate(0, 0.045, 0); hSec.position.z = 0.0255;
    [hHour, hMin, hSec].forEach(function (h) { h.castShadow = false; });
    clock.position.copy(V(P.clock));
    let clockShown = 0;
    let clockRealSec = 0;
    let lapse = null; // { from, to, t, dur, done }
    function timeLapse(minutes, seconds, done) { lapse = { from: clockShown, to: clockShown + minutes, t: 0, dur: seconds, done: done }; }
    function tickClock(dt, elapsed) {
      clockRealSec += dt;
      if (lapse) {
        lapse.t += dt;
        const k = Math.min(1, lapse.t / lapse.dur);
        clockShown = lapse.from + (lapse.to - lapse.from) * ease(k);
        if (k >= 1) { const d = lapse.done; lapse = null; if (d) d(); }
      } else {
        // The hands follow the sim's clock: they catch up after a step and creep in real time between steps,
        // but never run more than five minutes ahead of it.
        const target = ctx.getState().clockMin || 0;
        if (clockShown < target - 0.5) clockShown += Math.max(dt / 60, (target - clockShown) * Math.min(1, dt * 2.5));
        else if (clockShown < target + 5) clockShown += dt / 60;
      }
      hMin.rotation.z = -(clockShown % 60) / 60 * Math.PI * 2;
      hHour.rotation.z = -((clockShown / 60) % 12) / 12 * Math.PI * 2;
      const secNow = typeof elapsed === "number" && elapsed > 0 ? elapsed : clockRealSec;
      const wholeSec = Math.floor(secNow);
      const frac = secNow - wholeSec;
      const mechBounce = frac < 0.08 ? Math.sin((frac / 0.08) * Math.PI) * 0.022 : 0;
      hSec.rotation.z = lapse ? -(secNow * 9) : -((wholeSec % 60) / 60) * Math.PI * 2 - mechBounce;
    }

    // ----- Light switch on the wall by the house door -----
    const sw = new THREE.Group(); group.add(sw);
    mesh(new THREE.BoxGeometry(0.008, 0.115, 0.07), mat({ color: 0xd8d4c8, roughness: 0.6 }), sw);
    const toggle = mesh(new THREE.BoxGeometry(0.014, 0.024, 0.01), mat({ color: 0xeeeae0, roughness: 0.5 }), sw);
    toggle.geometry.translate(-0.007, 0, 0); toggle.position.set(-0.004, 0, 0); toggle.rotation.z = -0.5;
    sw.position.copy(V(P.lightSwitch));
    const swHit = new THREE.Mesh(own(new THREE.BoxGeometry(0.06, 0.2, 0.16)), own(new THREE.MeshBasicMaterial({ visible: false })));
    sw.add(swHit);

    // Dimming: every light and every baked or reflected contribution scales with the room's brightness.
    const dimTargets = [];
    let dimNow = 1;
    function collectDimTargets() {
      dimTargets.length = 0;
      const seen = new Set();
      scene.traverse(function (o) {
        if (o.isLight && o !== uvSpot && o !== daySpill && o !== dayFill) dimTargets.push({ o: o, k: "intensity", v: o.intensity });
        const ms = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
        ms.forEach(function (m) {
          if (seen.has(m) || m.userData.act1NoDim) return;
          seen.add(m);
          if (m.lightMap) dimTargets.push({ o: m, k: "lightMapIntensity", v: m.lightMapIntensity });
          if ("envMapIntensity" in m) dimTargets.push({ o: m, k: "envMapIntensity", v: m.envMapIntensity });
          if (m.emissive && m.emissiveIntensity > 0 && (m.emissive.r + m.emissive.g + m.emissive.b) > 0.01) dimTargets.push({ o: m, k: "emissiveIntensity", v: m.emissiveIntensity });
          if (m.isShaderMaterial && m.uniforms && m.uniforms.uOpacity) dimTargets.push({ o: m.uniforms.uOpacity, k: "value", v: m.uniforms.uOpacity.value });
        });
      });
      if ("environmentIntensity" in scene) dimTargets.push({ o: scene, k: "environmentIntensity", v: scene.environmentIntensity });
      if ("backgroundIntensity" in scene) dimTargets.push({ o: scene, k: "backgroundIntensity", v: scene.backgroundIntensity });
    }
    function applyDim(d) {
      dimNow = d;
      for (let i = 0; i < dimTargets.length; i++) {
        const t = dimTargets[i];
        let scale = d;
        if (t.o && t.o.isLight && t.o.name === "fixture_sun" && d < 0.1) scale = d * 0.12;
        t.o[t.k] = t.v * scale;
      }
    }
    function setRoomLight(on) {
      const from = dimNow, to = on ? 1 : 0.045;
      if (from === 1 && !on) collectDimTargets();
      // A fluorescent tube does not fade: it drops, flickers once, and goes.
      tween(on ? 0.5 : 0.32, function (k) {
        const flick = on ? (k < 0.3 ? 0.25 : k < 0.45 ? 0.05 : k < 0.6 ? 0.6 : 1) : (k < 0.35 ? 0.4 : k < 0.5 ? 0.7 : k < 0.8 ? 0.2 : 0);
        applyDim(on ? from + (to - from) * flick : to + (from - to) * flick);
      }, function () { applyDim(to); });
      tween(0.12, function (k) { toggle.rotation.z = (on ? 0.5 : -0.5) + (on ? -1 : 1) * ease(k); });
      if (ctx.audio && ctx.audio.playSfx) ctx.audio.playSfx("sfx_lamp_switch");
      setFlag("lightOn", on);
      checkDark();
    }

    // ----- Garage door, daylight and the driveway beyond it -----
    const doorNode = ctx.root.getObjectByName("garage_door");
    const doorClip = new THREE.Plane(new THREE.Vector3(0, -1, 0), P.door.clipY);
    let doorK = 0;
    let doorY0 = 0;
    if (doorNode) {
      doorY0 = doorNode.position.y;
      ctx.renderer.localClippingEnabled = true;
      doorNode.traverse(function (o) {
        if (!o.material) return;
        const ms = Array.isArray(o.material) ? o.material : [o.material];
        const cl = ms.map(function (m) { const c = own(m.clone()); c.clippingPlanes = [doorClip]; c.clipShadows = true; return c; });
        o.material = Array.isArray(o.material) ? cl : cl[0];
      });
    }
    const outside = new THREE.Group(); group.add(outside);
    const driveTex = canvasTex(512, 512, function (g, w, h) {
      g.fillStyle = "#b9b5aa"; g.fillRect(0, 0, w, h);
      const r = rnd(21);
      for (let i = 0; i < 5000; i++) { g.fillStyle = "rgba(" + (r() > 0.5 ? "255,255,255" : "40,40,40") + "," + r() * 0.08 + ")"; g.fillRect(r() * w, r() * h, 2, 2); }
      g.strokeStyle = "rgba(60,60,60,0.6)"; g.lineWidth = 4; g.beginPath(); g.moveTo(0, h * 0.5); g.lineTo(w, h * 0.5); g.moveTo(w * 0.5, 0); g.lineTo(w * 0.5, h); g.stroke();
      g.fillStyle = "rgba(40,30,20,0.25)"; g.beginPath(); g.ellipse(w * 0.3, h * 0.2, 40, 26, 0, 0, 7); g.fill();
    });
    const noDim = function (m) { m.userData.act1NoDim = true; return m; };
    const basic = function (opts) { opts.fog = false; return noDim(own(new THREE.MeshBasicMaterial(opts))); };
    const grassTex = canvasTex(256, 256, function (g, w, h) {
      g.fillStyle = "#4f6a35"; g.fillRect(0, 0, w, h);
      const r = rnd(31);
      for (let i = 0; i < 9000; i++) { g.fillStyle = "rgba(" + (r() > 0.5 ? "120,150,70" : "30,48,22") + "," + (0.1 + r() * 0.25) + ")"; g.fillRect(r() * w, r() * h, 1.5, 3 + r() * 3); }
    });
    grassTex.wrapS = grassTex.wrapT = THREE.RepeatWrapping; grassTex.repeat.set(14, 8);
    driveTex.wrapS = driveTex.wrapT = THREE.RepeatWrapping; driveTex.repeat.set(2, 2);
    const drive = new THREE.Mesh(own(new THREE.PlaneGeometry(6.4, 8)), basic({ map: driveTex, color: 0xc9c2b4 }));
    drive.rotation.x = -Math.PI / 2; drive.position.set(0, -0.012, 7.2); outside.add(drive);
    const lawn = new THREE.Mesh(own(new THREE.PlaneGeometry(40, 9)), basic({ map: grassTex, color: 0xd8e0c4 }));
    lawn.rotation.x = -Math.PI / 2; lawn.position.set(0, -0.03, 7.6); outside.add(lawn);
    const walk = new THREE.Mesh(own(new THREE.PlaneGeometry(40, 1.3)), basic({ map: driveTex, color: 0xb8b2a6 }));
    walk.rotation.x = -Math.PI / 2; walk.position.set(0, -0.02, 11.6); outside.add(walk);
    const road = new THREE.Mesh(own(new THREE.PlaneGeometry(40, 7)), basic({ color: 0x4a4b4d }));
    road.rotation.x = -Math.PI / 2; road.position.set(0, -0.04, 16.2); outside.add(road);
    const farLawn = new THREE.Mesh(own(new THREE.PlaneGeometry(60, 12)), basic({ map: grassTex, color: 0xc4d0b0 }));
    farLawn.rotation.x = -Math.PI / 2; farLawn.position.set(0, -0.05, 25); outside.add(farLawn);
    const streetTex = canvasTex(2048, 512, function (g, w, h) {
      const sky = g.createLinearGradient(0, 0, 0, h);
      sky.addColorStop(0, "#8fb4dc"); sky.addColorStop(0.7, "#cfdfee"); sky.addColorStop(1, "#e9ecea");
      g.fillStyle = sky; g.fillRect(0, 0, w, h);
      const r = rnd(41);
      for (let i = 0; i < 5; i++) { g.fillStyle = "rgba(255,255,255,0.5)"; g.beginPath(); g.ellipse(r() * w, 60 + r() * 120, 120 + r() * 160, 18 + r() * 16, 0, 0, 7); g.fill(); }
      // bare October trees and three houses across the street
      for (let i = 0; i < 16; i++) {
        const x = r() * w, base = h, top = 150 + r() * 120;
        g.strokeStyle = "rgba(60,48,38,0.85)"; g.lineWidth = 7; g.beginPath(); g.moveTo(x, base); g.lineTo(x + (r() - 0.5) * 20, top + 90); g.stroke();
        for (let j = 0; j < 60; j++) { g.fillStyle = "rgba(" + (r() > 0.4 ? "168,104,40" : "120,70,30") + "," + (0.25 + r() * 0.4) + ")"; g.beginPath(); g.arc(x + (r() - 0.5) * 170, top + r() * 130, 8 + r() * 16, 0, 7); g.fill(); }
      }
      [[260, "#c9bfa9", "#5b4a40"], [900, "#b9c1c4", "#3f4448"], [1560, "#cdb59a", "#5a3d33"]].forEach(function (hh) {
        const x = hh[0], y = 300, ww = 380, ht = 212;
        g.fillStyle = hh[2]; g.beginPath(); g.moveTo(x - 30, y); g.lineTo(x + ww / 2, y - 110); g.lineTo(x + ww + 30, y); g.fill();
        g.fillStyle = hh[1]; g.fillRect(x, y, ww, ht);
        g.fillStyle = "rgba(40,52,64,0.9)"; [[40, 40], [150, 40], [280, 40]].forEach(function (wn) { g.fillRect(x + wn[0], y + wn[1], 60, 70); });
        g.fillStyle = "#6a2f24"; g.fillRect(x + 205, y + 110, 46, 102);
        g.strokeStyle = "rgba(255,255,255,0.7)"; g.lineWidth = 3; [[40, 40], [150, 40], [280, 40]].forEach(function (wn) { g.strokeRect(x + wn[0], y + wn[1], 60, 70); });
      });
    });
    const sky = new THREE.Mesh(own(new THREE.PlaneGeometry(64, 16)), basic({ map: streetTex }));
    sky.position.set(0, 7.2, 30); sky.rotation.y = Math.PI; outside.add(sky);
    outside.visible = false;
    const daySpill = new THREE.SpotLight(0xfff1d6, 0, 14, 0.7, 0.6, 1.1);
    daySpill.position.set(0.6, 2.6, 7.5); daySpill.target.position.set(0.2, 0.2, 0.2);
    scene.add(daySpill); scene.add(daySpill.target);
    const dayFill = new THREE.HemisphereLight(0xdfeaff, 0x6a6458, 0);
    scene.add(dayFill);
    // epi-garage's sectional door (garage_shell.glb): four panels that roll up the tracks. Found once it loads.
    const DOOR_SEAL = 0.018, DOOR_SEC = (2.134 - 0.018) / 4, TRACK_R = 0.3, TRACK_TOP = 2.254, TRACK_V = TRACK_TOP - TRACK_R;
    const DOOR_TRAVEL = TRACK_V + TRACK_R * Math.PI / 2 - DOOR_SEAL + 0.05;
    let panels = null;
    function findPanels() {
      if (panels) return panels;
      const ps = [0, 1, 2, 3].map(function (i) { return scene.getObjectByName("garage_door_panel_" + i); });
      if (!ps[0] || !ps[3]) return null;
      panels = ps.map(function (o) { return { o: o, y0: o.position.y }; });
      const handle = scene.getObjectByName("garage_door_handle");
      if (handle) ps[0].attach(handle);
      drive.visible = false; // the shell has its own driveway
      return panels;
    }
    function trackPoint(u, out) {
      // Door-local: up the vertical track, around the radius, then back along the horizontal track (-z).
      if (u <= TRACK_V) return out.set(0, u, 0);
      const arc = (u - TRACK_V) / TRACK_R;
      if (arc <= Math.PI / 2) return out.set(0, TRACK_V + TRACK_R * Math.sin(arc), -TRACK_R + TRACK_R * Math.cos(arc));
      return out.set(0, TRACK_TOP, -TRACK_R - (u - TRACK_V - TRACK_R * Math.PI / 2));
    }
    const tpA = new THREE.Vector3(), tpB = new THREE.Vector3();
    function rollPanels(k) {
      const ps = findPanels();
      if (!ps) return false;
      const d = k * DOOR_TRAVEL;
      for (let i = 0; i < ps.length; i++) {
        const u = ps[i].y0 + d;
        trackPoint(u, tpA); trackPoint(u + DOOR_SEC, tpB);
        ps[i].o.position.set(ps[i].o.position.x, tpA.y, tpA.z);
        ps[i].o.rotation.x = Math.atan2(tpB.z - tpA.z, tpB.y - tpA.y);
      }
      return true;
    }
    function applyDoor(k) {
      doorK = k;
      if (rollPanels(k)) doorHandle.visible = false;
      else if (doorNode) doorNode.position.y = doorY0 + k * P.door.lift;
      outside.visible = k > 0.002;
      daySpill.intensity = 46 * k;
      dayFill.intensity = 0.55 * k;
      const open = k > 0.8;
      if (open !== !!S.flags.doorOpen) { setFlag("doorOpen", open); checkDark(); }
    }
    const doorHandle = mesh(new THREE.BoxGeometry(0.16, 0.03, 0.035), mat({ color: 0x2a2a2c, metalness: 0.7, roughness: 0.5 }));
    doorHandle.position.copy(V(P.door.handle));
    const doorHit = new THREE.Mesh(own(new THREE.BoxGeometry(2.6, 2.2, 0.1)), own(new THREE.MeshBasicMaterial({ visible: false })));
    doorHit.position.set(P.door.handle[0], 1.1, P.door.z - 0.03); group.add(doorHit);
    const STATION_DOOR = {
      pos: P.doorStand.pos, look: P.doorStand.look,
      drag: {
        axis: "y", sign: 1, pixels: 520, holdSec: 2.6,
        // At either end the door stays put until the hold is released, and it stays up while the engine runs.
        when: function () { if (!holding) doorLatched = false; return !doorLatched && !S.flags.engineOn; },
        holdDir: function () { return doorHoldDir; },
        get: function () { return doorK; },
        set: function (k, dk) {
          applyDoor(k); doorHandle.position.y = P.door.handle[1] + k * P.door.lift;
          setLoop("door", 0.22, { type: "lowpass", freq: 260, osc: [[46, "sawtooth", 0.25, 180]], am: [11, 0.08] });
          if (Math.floor(k * 14) !== Math.floor((k - dk) * 14)) burst(0.04, 0.06, "bandpass", 1900, 3);
          if (k === 1 || k === 0) { setLoop("door", 0); burst(0.16, 0.16, "lowpass", 180, 0.8); doorHoldDir = k === 1 ? -1 : 1; doorLatched = true; lastProgressAt = now; after(0.5, leaveStation); }
        },
        idle: function () { setLoop("door", 0); }
      }
    };
    let doorHoldDir = 1;
    let doorLatched = false;

    // ----- Engine: start, idle shake, exhaust haze, stop -----
    // epi-garage's car (garage_car.glb) is attached to the scene, beside garage.glb's root: take the prop_car with geometry.
    let carNode = null;
    scene.traverse(function (o) { if (!carNode && o.name === "prop_car" && !new THREE.Box3().setFromObject(o).isEmpty()) carNode = o; });
    const carHome = carNode ? carNode.position.clone() : new THREE.Vector3();
    const carRot = carNode ? carNode.rotation.clone() : new THREE.Euler();
    let engine = 0; // 0 off, 1 idling; in between while cranking or dying
    let engineTarget = 0;
    const lampL = new THREE.PointLight(0xffb040, 0, 1.6, 2); const lampR = new THREE.PointLight(0xffb040, 0, 1.6, 2);
    lampL.position.set(-2.25, 0.62, -1.82); lampR.position.set(-1.0, 0.62, -1.72);
    scene.add(lampL); scene.add(lampR);
    const hazeTex = canvasTex(64, 64, function (g) { const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, "rgba(255,255,255,0.55)"); gr.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = gr; g.fillRect(0, 0, 64, 64); });
    const hazeMat = own(new THREE.SpriteMaterial({ map: hazeTex, transparent: true, depthWrite: false, opacity: 0.1, color: 0xdfe3e8 }));
    const haze = [];
    for (let i = 0; i < 26; i++) { const s = new THREE.Sprite(hazeMat.clone()); own(s.material); s.visible = false; group.add(s); haze.push({ s: s, t: -1, life: 0, v: new THREE.Vector3() }); }
    let hazeAcc = 0;
    function tickEngine(dt, elapsed) {
      if (engine !== engineTarget) engine = Math.max(0, Math.min(1, engine + Math.sign(engineTarget - engine) * dt / (engineTarget ? 0.9 : 0.5)));
      if (carNode) {
        const a = engine * (1 + 0.5 * Math.sin(elapsed * 2.1));
        carNode.position.set(carHome.x + Math.sin(elapsed * 83) * 0.00045 * a, carHome.y + Math.sin(elapsed * 97) * 0.0006 * a, carHome.z);
        carNode.rotation.set(carRot.x, carRot.y, carRot.z + Math.sin(elapsed * 71) * 0.0005 * a);
      }
      hazeAcc += dt * engine * 9;
      while (hazeAcc > 1) {
        hazeAcc -= 1;
        const h = haze.find(function (x) { return x.t < 0; });
        if (!h) break;
        h.t = 0; h.life = 2.6 + Math.random() * 1.4;
        h.s.position.set(P.tailpipe[0] + (Math.random() - 0.5) * 0.04, P.tailpipe[1], P.tailpipe[2]);
        h.v.set((Math.random() - 0.5) * 0.12, 0.1 + Math.random() * 0.1, 0.45 + Math.random() * 0.3 * (doorK > 0.5 ? 1 : 0.2));
        h.s.visible = true;
      }
      for (let i = 0; i < haze.length; i++) {
        const h = haze[i];
        if (h.t < 0) continue;
        h.t += dt;
        const k = h.t / h.life;
        if (k >= 1) { h.t = -1; h.s.visible = false; continue; }
        h.s.position.addScaledVector(h.v, dt);
        const sc = 0.1 + k * 0.75; h.s.scale.set(sc, sc, sc);
        h.s.material.opacity = 0.11 * Math.sin(Math.PI * Math.min(1, k * 1.15)) * dimNow;
      }
      const g = distGain(V([-1.5, 0.8, -1.4]), 1, 9);
      if (engine > 0.02) setLoop("engine", 0.3 * engine * (0.35 + 0.65 * g), { type: "lowpass", freq: 210, noise: 0.5, osc: [[27.5, "sawtooth", 0.5, 150], [55, "square", 0.12, 240], [82.5, "sawtooth", 0.08, 300]], am: [13.75, 0.1] });
      else setLoop("engine", 0);
    }
    function pressFob() {
      const btn = keyGroup.userData.startBtn;
      const led = keyGroup.userData.led;
      const btnY = keyGroup.userData.startBtnY != null ? keyGroup.userData.startBtnY : 0.0135;
      tween(0.5, function (k) {
        btn.material.emissiveIntensity = k < 0.7 ? 0.55 : 0;
        if (led) led.material.emissiveIntensity = k < 0.7 ? 2.4 : 0;
        btn.position.y = btnY - (k < 0.25 ? 0.0012 : 0);
      });
      blip(2400, 2400, 0.05, 0.03, "square");
      if (!S.done.coolant_in && !S.flags.engineOn) return;
      if (!S.flags.engineOn && !S.done.engine_on) {
        const r = STORY.canDo(S, "engine_on");
        if (!r.ok) { if (r.reason === "door_down") { flashLamps(1); after(0.4, function () { sayAlternate("p_door_first"); }); } return; }
        flashLamps(2);
        after(0.55, function () {
          for (let i = 0; i < 7; i++) { burst(0.09, 0.2, "lowpass", 520, 1.2, i * 0.12); blip(95, 70, 0.09, 0.12, "sawtooth", i * 0.12); }
          after(0.8, function () { engineTarget = 1; burst(0.5, 0.22, "lowpass", 300, 0.7); doStep("engine_on"); });
        });
      } else if (S.flags.engineOn && S.done.idle_done) {
        flashLamps(1);
        engineTarget = 0;
        after(0.5, function () { burst(0.3, 0.1, "lowpass", 160, 0.8); doStep("engine_off"); });
      }
    }
    function flashLamps(n) {
      tween(0.32 * n, function (k) { const on = Math.floor(k * n * 2) % 2 === 0 && k < 1; lampL.intensity = lampR.intensity = on ? 1.6 : 0; });
      for (let i = 0; i < n; i++) blip(1900, 1900, 0.06, 0.04, "square", i * 0.32);
    }

    // ----- The stock valve on the bypass hose (the source of the leak) and the dye trail -----
    const valve = new THREE.Group(); group.add(valve);
    const nylon = storyMat(window.EPIPHANY_ACT1_MATERIALS.createNylonMaterial(THREE));
    const vBodyA = mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.034, 28, 1, true), nylon, valve); vBodyA.position.y = 0.019; // open tube: the dome closes the top, the sawn face the bottom, so the bore shows once it is cut
    const vBodyB = mesh(new THREE.CylinderGeometry(0.03, 0.027, 0.03, 28), nylon, valve); vBodyB.position.y = -0.017;
    const vFlange = mesh(new THREE.CylinderGeometry(0.0335, 0.0335, 0.006, 28), mat({ color: 0x232427, roughness: 0.5 }), valve);
    const vCap = mesh(new THREE.SphereGeometry(0.03, 24, 10, 0, Math.PI * 2, 0, Math.PI / 2), nylon, valve); vCap.scale.y = 0.45; vCap.position.y = 0.036;
    // Ports a, b, c: a barb, a short hose and a worm clamp each. Two bolts through the ears hold it to a bracket.
    // Stage 2 takes these apart one by one, so each part stays its own mesh.
    const valveParts = { ports: {}, bolts: {}, top: [vBodyA, vCap], bottom: [vBodyB, vFlange] };
    const hoseMat = mat({ color: 0x0c0c0d, roughness: 0.85 });
    const clampMat = mat({ color: 0xc2c5c8, metalness: 1, roughness: 0.3 });
    [["a", 0, 0.02, 1, 0], ["b", 0, -0.016, -1, 0], ["c", 1, -0.016, 0, 1]].forEach(function (b) {
      const barb = mesh(new THREE.CylinderGeometry(0.0095, 0.0095, 0.05, 16), nylon, valve);
      barb.rotation.z = Math.PI / 2; barb.rotation.y = b[4] ? Math.PI / 2 : 0;
      barb.position.set(b[4] ? 0 : b[3] * 0.05, b[2], b[4] ? 0.05 : 0);
      const axis = new THREE.Vector3(b[4] ? 0 : b[3], 0, b[4] ? 1 : 0);
      const hose = mesh(new THREE.CylinderGeometry(0.0125, 0.0125, 0.07, 16), hoseMat, valve);
      hose.rotation.copy(barb.rotation); hose.position.copy(barb.position).multiplyScalar(1.9); hose.position.y = b[2];
      const clamp = new THREE.Group(); valve.add(clamp);
      clamp.rotation.copy(barb.rotation); clamp.position.copy(barb.position).multiplyScalar(1.45); clamp.position.y = b[2];
      const band = mesh(new THREE.CylinderGeometry(0.0138, 0.0138, 0.009, 16, 1, true), clampMat, clamp);
      const housing = mesh(new THREE.BoxGeometry(0.01, 0.009, 0.008), clampMat, clamp); housing.position.set(0, 0, 0.0155);
      const screw = mesh(new THREE.CylinderGeometry(0.0032, 0.0032, 0.012, 6), clampMat, clamp); screw.rotation.z = Math.PI / 2; screw.position.set(0.004, 0, 0.0185);
      valveParts.ports[b[0]] = { barb: barb, hose: hose, clamp: clamp, band: band, screw: screw, axis: axis, hoseHome: hose.position.clone(), clampHome: clamp.position.clone() };
      void housing;
    });
    [["a", 1, 1], ["b", -1, -1]].forEach(function (e) {
      const ear = mesh(new THREE.BoxGeometry(0.02, 0.008, 0.02), nylon, valve); ear.position.set(e[1] * 0.03, 0, e[2] * 0.026);
      const bolt = mesh(new THREE.CylinderGeometry(0.005, 0.005, 0.006, 6), mat({ color: 0x9a9da0, metalness: 1, roughness: 0.4 }), valve); bolt.position.set(e[1] * 0.032, 0.007, e[2] * 0.028);
      const shank = mesh(new THREE.CylinderGeometry(0.003, 0.003, 0.022, 10), bolt.material, bolt); shank.position.y = -0.013;
      valveParts.bolts[e[0]] = { bolt: bolt, ear: ear, home: bolt.position.clone() };
      valveParts.bottom.push(ear);
    });
    valve.position.copy(V(P.valve)); valve.rotation.set(0.0, Math.PI / 2 + 0.38, 0.0);

    // UV-reactive dye: visible only inside the flashlight's cone, and only when the room is dark enough to see it.
    const uvUniforms = { uPos: { value: new THREE.Vector3() }, uDir: { value: new THREE.Vector3(0, 0, -1) }, uOn: { value: 0 }, uCos: { value: Math.cos(0.36) }, uDark: { value: 0 } };
    function uvMaterial(map) {
      const m = own(new THREE.ShaderMaterial({
        transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
        polygonOffset: true, polygonOffsetFactor: -4,
        uniforms: Object.assign({ uMap: { value: map || null }, uUseMap: { value: map ? 1 : 0 }, uGain: { value: 1 } }, uvUniforms),
        vertexShader: "varying vec3 vW; varying vec2 vUv; void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position,1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }",
        fragmentShader: [
          "uniform vec3 uPos; uniform vec3 uDir; uniform float uOn; uniform float uCos; uniform float uDark; uniform float uGain; uniform sampler2D uMap; uniform float uUseMap; varying vec3 vW; varying vec2 vUv;",
          "void main(){",
          "  vec3 L = vW - uPos; float d = length(L); float c = dot(L / max(d, 0.0001), uDir);",
          "  float cone = smoothstep(uCos, uCos + 0.045, c) / (1.0 + d * d * 0.55);",
          "  float a = uUseMap > 0.5 ? texture2D(uMap, vUv).a : smoothstep(0.5, 0.12, length(vUv - 0.5));",
          "  float g = a * cone * uOn * uDark * uGain;",
          "  gl_FragColor = vec4(vec3(0.62, 1.0, 0.12) * g * 2.6, g);",
          "}"
        ].join("\n")
      }));
      m.userData.act1NoDim = true;
      return m;
    }
    const stainGlow = new THREE.Mesh(stain.geometry, uvMaterial(glowTex));
    stainGlow.position.copy(stain.position); stainGlow.position.y += 0.0008; stainGlow.rotation.copy(stain.rotation);
    cardboard.add(stainGlow);
    const trail = [];
    const trailMat = uvMaterial(null);
    function buildTrail() {
      // The dye runs down from the valve's seam. Each blob is laid on whatever surface is really there.
      const rc = new THREE.Raycaster();
      const from = V(P.valve), to = V(P.drip);
      const n = 40;
      for (let i = 1; i <= n; i++) {
        const k = i / n;
        const x = from.x + (to.x - from.x) * k + Math.sin(k * 9) * 0.025;
        const z = from.z + (to.z - from.z) * k + Math.cos(k * 7) * 0.02;
        rc.set(new THREE.Vector3(x, from.y + 0.02, z), new THREE.Vector3(0, -1, 0));
        rc.far = from.y;
        const hits = rc.intersectObject(carNode || ctx.root, true);
        if (!hits.length) continue;
        const h = hits[0];
        const nrm = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : new THREE.Vector3(0, 1, 0);
        const q = new THREE.Mesh(own(new THREE.PlaneGeometry(1, 1)), trailMat);
        const sz = 0.02 + ((i * 37) % 10) * 0.0016;
        q.scale.set(sz * 0.8, sz * 2.2, 1);
        q.position.copy(h.point).addScaledVector(nrm, 0.0015);
        q.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), nrm);
        group.add(q);
        trail.push(q);
      }
    }
    if (carNode) buildTrail();
    // The crack: a hairline on the valve's seam that is wet, and bright under UV.
    const crackGlow = new THREE.Mesh(own(new THREE.CylinderGeometry(0.0342, 0.0342, 0.005, 28, 1, true, 0.4, 1.9)), uvMaterial(null));
    crackGlow.material.uniforms.uGain.value = 1.6;
    valve.add(crackGlow);
    const crackWet = mesh(new THREE.CylinderGeometry(0.0339, 0.0339, 0.0016, 28, 1, true, 0.5, 1.6), own(new THREE.MeshPhysicalMaterial({ color: 0x050505, roughness: 0.05, clearcoat: 1 })), valve);
    crackWet.castShadow = false;
    const runGlow = new THREE.Mesh(own(new THREE.PlaneGeometry(0.014, 0.05)), uvMaterial(null));
    runGlow.position.set(0.012, -0.03, 0.031); valve.add(runGlow);
    let trailSeenAt = -1, crackDwell = 0;

    function checkDark() {
      const dark = !S.flags.lightOn && !S.flags.doorOpen;
      uvUniforms.uDark.value = dark ? 1 : (S.flags.lightOn ? 0.08 : 0.3);
      if (dark && !S.done.dark && STORY.canDo(S, "dark").ok) doStep("dark");
    }
    function setUv(on) {
      uvOn = on;
      blip(on ? 1500 : 1100, 900, 0.03, 0.05, "square");
      tween(0.12, function (k) { const v = on ? k : 1 - k; uvLevel = v; lensMat.emissiveIntensity = 1.4 * v; uvUniforms.uOn.value = v; });
    }
    // A 365 nm torch gives off little visible light: a faint violet pool in the dark, next to nothing in a lit room.
    // The dye's glow comes from its own shader, not from this light.
    let uvLevel = 0;
    function tickUv(dt) {
      uvSpot.intensity = uvLevel * (uvUniforms.uDark.value >= 1 ? 3.0 : 0.35);
      if (held && held.id === "flash") {
        flash.getWorldPosition(tmpV);
        tmpV2.set(0, 0, -1).applyQuaternion(flash.quaternion);
        uvSpot.position.copy(tmpV).addScaledVector(tmpV2, 0.08);
        uvSpot.target.position.copy(tmpV).addScaledVector(tmpV2, 2);
        uvUniforms.uPos.value.copy(uvSpot.position);
        uvUniforms.uDir.value.copy(tmpV2);
      } else if (uvOn) setUv(false);
      if (!uvOn || !S.done.dark || S.done.uv_crack) return;
      const inCone = function (p, slack) { tmpV.copy(p).sub(uvUniforms.uPos.value); const d = tmpV.length(); return d < 3.2 && tmpV.normalize().dot(uvUniforms.uDir.value) > uvUniforms.uCos.value + (slack || 0.01); };
      if (!S.done.uv_trail) {
        let lit = false;
        for (let i = 0; i < trail.length && !lit; i++) lit = inCone(trail[i].position);
        if (!lit) { stainGlow.getWorldPosition(tmpV2); lit = inCone(tmpV2); }
        if (lit) { doStep("uv_trail"); say("p_there"); trailSeenAt = now; }
      } else {
        valve.getWorldPosition(tmpV2);
        crackDwell = inCone(tmpV2, 0.025) ? crackDwell + dt : 0;
        if (crackDwell > 0.9 && now - trailSeenAt > 2.5) { doStep("uv_crack"); say("p_plastic", { pair: true }); }
      }
    }

    // =====================================================================
    // Interactions
    // =====================================================================
    const STATION_CROUCH = {
      pos: P.crouch.pos, look: P.crouch.look,
      drag: {
        axis: "x", sign: -1, pixels: 380, holdSec: 1.8,
        when: function () { return !S.done.cardboard_out; },
        get: function () { return cardK; },
        set: function (k, dk) {
          cardK = k;
          cardboard.position.z = P.cardboard[2] - P.cardboardSlide * ease(k);
          cardboard.rotation.y = 0.06 + 0.05 * ease(k);
          setLoop("scrape", 0.16, { type: "bandpass", freq: 900, q: 0.6 });
          if (k >= 1) { setLoop("scrape", 0); doStep("cardboard_out"); }
        },
        idle: function () { setLoop("scrape", 0); }
      }
    };

    addItem({ id: "stub", label: "Pay stub", mesh: stub, when: function () { return !held || held.id === "stub"; }, action: function () {
      if (held && held.id === "stub") { putDown(); return; }
      take("stub", stub, STUB_READ);
      burst(0.12, 0.05, "highpass", 3200, 0.7);
      if (!S.done.stub_read) doStep("stub_read");
    } });
    addItem({ id: "cardboard", label: "Cardboard", mesh: cardSheet, when: function () { return !held || held.id === "towel"; }, action: function () {
      if (towelState === "held") { dabTowel(); return; }
      enterStation(STATION_CROUCH);
    } });
    addItem({ id: "towel", label: "Paper towels", mesh: rollBody, when: function () { return towelState === "roll" && S.done.drop_seen && !held; }, action: function () {
      towelState = "pull";
      burst(0.5, 0.05, "highpass", 2400, 0.6);
      tween(0.55, function (k) { tailPose(0.05 + 0.23 * ease(k)); roll.rotation.y = -ease(k) * 1.6; }, function () {
        burst(0.09, 0.16, "highpass", 3800, 0.9);
        sheet.scale.set(1, 1, 1);
        rumple(0.03);
        towelState = "held";
        take("towel", sheet, TOWEL_HOLD);
      });
    } });
    function dabTowel() {
      if (towelState !== "held" || S.done.towel_dab) return;
      towelState = "dabbing";
      enterStation(STATION_CROUCH);
      after(0.7, dabTowelNow);
    }
    function dabTowelNow() {
      const h = held; held = null;
      const p0 = sheet.position.clone(), q0 = sheet.quaternion.clone();
      stain.getWorldPosition(tmpV);
      const target = tmpV.clone(); target.y = 0.016;
      const flat = new THREE.Quaternion().setFromEuler(new THREE.Euler(-Math.PI / 2, 0, 0.3));
      tween(0.5, function (k) { const e = ease(k); sheet.position.lerpVectors(p0, target, e); sheet.quaternion.slerpQuaternions(q0, flat, e); }, function () {
        burst(0.1, 0.04, "lowpass", 700, 0.7);
        // The towel wicks the coolant up from where it touches.
        tween(1.3, function (k) {
          const r = 12 + 34 * ease(k);
          const gr = towelWetCtx.createRadialGradient(128, 140, 0, 128, 140, r);
          gr.addColorStop(0, "rgba(118,150,60,0.10)"); gr.addColorStop(0.75, "rgba(138,165,72,0.07)"); gr.addColorStop(1, "rgba(138,165,72,0)");
          towelWetCtx.fillStyle = gr; towelWetCtx.beginPath(); towelWetCtx.arc(128, 140, r, 0, 7); towelWetCtx.fill();
          towelWetTex.needsUpdate = true;
        }, function () {
          towelState = "shown";
          take("towel", sheet, TOWEL_SHOW);
          after(1.1, function () { doStep("towel_dab"); say("p_coolant"); });
          after(4.2, function () { if (held && held.id === "towel") putDown(function () { towelState = "down"; }); else towelState = "down"; });
        });
      });
      void h;
    }

    function startPour(who) {
      const obj = who === "dye" ? dye : jug;
      const isDye = who === "dye";
      held = null;
      syncDocReadClass();
      enterStation(RES_STATION);
      pour = { who: who, phase: "cap" };
      const p0 = obj.position.clone(), q0 = obj.quaternion.clone();
      const neck = new THREE.Vector3(P.reservoirCap[0], P.reservoirCap[1] + 0.016, P.reservoirCap[2]);
      const tilt = isDye ? -2.05 : -1.72;
      const yawFace = isDye ? Math.PI * 0.82 : 0;
      const tiltQ = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, yawFace, tilt, "ZYX"));
      const spoutOffset = new THREE.Vector3(obj.userData.neckX || 0, obj.userData.neck + 0.012, 0).applyQuaternion(tiltQ);
      const hover = neck.clone().add(new THREE.Vector3(0, isDye ? 0.045 : 0.055, 0)).sub(spoutOffset);
      const approach = hover.clone().add(new THREE.Vector3(0.05, 0.055, -0.035));
      const upQ = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, yawFace, -0.15, "ZYX"));
      const cap = obj.userData.cap;
      const capAside = new THREE.Vector3(0.05, obj.userData.neck - 0.1, 0.06);
      const doPour = function () {
        // Bring the bottle over the neck, unscrew its cap, tip it, pour, right it, cap it.
        tween(0.6, function (k) { const e = ease(k); obj.position.lerpVectors(p0, approach, e); obj.quaternion.slerpQuaternions(q0, upQ, e); }, function () {
          for (let i = 0; i < 5; i++) burst(0.03, 0.05, "bandpass", 2600, 4, i * 0.09);
          tween(0.5, function (k) { cap.rotation.y = k * 9; cap.position.y = obj.userData.capHome.y + k * 0.012; }, function () {
            tween(0.3, function (k) { cap.position.lerpVectors(obj.userData.capHome.clone().setY(obj.userData.capHome.y + 0.012), capAside, ease(k)); cap.visible = k < 0.98; }, function () {
              const a0 = obj.position.clone();
              tween(0.55, function (k) { const e = ease(k); obj.position.lerpVectors(a0, hover, e); obj.quaternion.slerpQuaternions(upQ, tiltQ, e); }, function () {
                const dur = isDye ? 1.5 : 3.2;
                const l0 = levelK, d0 = dyeMix;
                tween(dur, function (k) {
                  tmpV.set(obj.userData.neckX || 0, obj.userData.neck + 0.012, 0).applyMatrix4(obj.matrixWorld);
                  const surf = level.position.y + LEVEL_H * level.scale.y;
                  const edge = Math.min(1, k * 8, (1 - k) * 8 + 0.02);
                  setStream(tmpV, surf, (isDye ? 1.5 : 3.2) * edge, now);
                  streamMat.color.setHex(isDye ? 0xd8ff3a : 0x8fd23a);
                  if (isDye) { dyeMix = d0 + (1 - d0) * ease(k); levelK = l0 + 0.04 * k; } else { levelK = l0 + (0.92 - l0) * k; }
                  applyLevel();
                  setLoop("pour", (isDye ? 0.07 : 0.16) * edge, { type: "bandpass", freq: isDye ? 2300 : 1300, q: 1.4, am: [isDye ? 0 : 5.5, isDye ? 0 : 0.05] });
                }, function () {
                  stream.visible = false; setLoop("pour", 0);
                  const b0 = obj.position.clone();
                  tween(0.45, function (k) { const e = ease(k); obj.position.lerpVectors(b0, a0, e); obj.quaternion.slerpQuaternions(tiltQ, upQ, e); }, function () {
                    cap.visible = true;
                    tween(0.5, function (k) { cap.position.lerpVectors(capAside, obj.userData.capHome, ease(k)); cap.rotation.y = (1 - k) * 9; }, function () {
                      for (let i = 0; i < 3; i++) burst(0.03, 0.05, "bandpass", 2600, 4, i * 0.08);
                      pour = null;
                      doStep(isDye ? "dye_in" : "coolant_in");
                      const fin = function () { held = { id: who, obj: obj, pose: POUR_CARRY, k: 1, fromPos: obj.position.clone(), fromQuat: obj.quaternion.clone(), sway: 0 }; putDown(); };
                      if (isDye) { fin(); } else {
                        // Put the reservoir cap back on.
                        const c0 = resCap.position.clone();
                        tween(0.5, function (k) { resCap.position.lerpVectors(c0, resCapHome.clone().setY(resCapHome.y + 0.012), ease(k)); }, function () {
                          tween(0.45, function (k) { resCap.rotation.y = (1 - k) * 8; resCap.position.y = resCapHome.y + 0.012 * (1 - k); }, function () { burst(0.04, 0.07, "bandpass", 1800, 3); fin(); after(0.5, leaveStation); });
                        });
                      }
                    });
                  });
                });
              });
            });
          });
        });
      };
      if (isDye) {
        // Take the reservoir cap off first and set it on the nearby support ledge.
        for (let i = 0; i < 5; i++) burst(0.03, 0.05, "bandpass", 1700, 4, 0.5 + i * 0.09);
        after(0.5, function () {
          tween(0.5, function (k) { resCap.rotation.y = k * 8; resCap.position.y = resCapHome.y + k * 0.012; }, function () {
            const c0 = resCap.position.clone();
            const c1 = new THREE.Vector3(resCapHome.x + 0.095, resCapHome.y - 0.004, resCapHome.z - 0.075);
            tween(0.45, function (k) { resCap.position.lerpVectors(c0, c1, ease(k)); resCap.position.y += Math.sin(k * Math.PI) * 0.04; }, doPour);
          });
        });
      } else doPour();
    }
    const resHit = new THREE.Mesh(own(new THREE.BoxGeometry(0.16, 0.2, 0.16)), own(new THREE.MeshBasicMaterial({ visible: false })));
    resHit.position.set(P.reservoir[0], P.reservoir[1], P.reservoir[2]); group.add(resHit);
    addItem({ id: "dye", label: "UV dye", mesh: dye, when: function () { return S.done.towel_dab && !S.done.dye_in && !pour && !(held && held.id === "dye"); }, action: function () { take("dye", dye, POUR_CARRY); } });
    addItem({ id: "jug", label: "Coolant", mesh: jug, when: function () { return S.done.dye_in && !S.done.coolant_in && !pour && !(held && held.id === "jug"); }, action: function () { take("jug", jug, POUR_CARRY); } });
    addItem({ id: "reservoir", label: "Coolant reservoir", mesh: resHit, when: function () { return !pour && held && ((held.id === "dye" && !S.done.dye_in) || (held.id === "jug" && !S.done.coolant_in)); }, action: function () { startPour(held.id); } });

    addItem({ id: "door", label: "Garage door", mesh: doorHit, when: function () { return S.done.coolant_in && !S.flags.engineOn; }, action: function () { doorLatched = false; enterStation(STATION_DOOR); } }); // a fresh press always moves the door, even if the last hold outlasted the close-up
    addItem({ id: "fob", label: "Keys", mesh: fobBody, when: function () { return S.done.coolant_in && !(held && held.id === "fob"); }, action: function () { take("fob", keyGroup, FOB_HOLD); } });
    const carHit = new THREE.Mesh(own(new THREE.BoxGeometry(1.9, 1.3, 4.4)), own(new THREE.MeshBasicMaterial({ visible: false })));
    carHit.position.set(-1.75, 0.75, 0.35); group.add(carHit);
    addItem({ id: "car_fob", label: "Start the engine", mesh: carHit, when: function () { return held && held.id === "fob"; }, action: pressFob });

    const hoseHit = new THREE.Mesh(own(new THREE.SphereGeometry(0.07, 10, 8)), own(new THREE.MeshBasicMaterial({ visible: false })));
    hoseHit.position.copy(V(P.hoseClip)); group.add(hoseHit);
    addItem({ id: "thermo", label: "Thermometer", mesh: tCase, when: function () { return S.done.engine_on && !thermoClipped && !(held && held.id === "thermo"); }, action: function () { take("thermo", thermo, THERMO_HOLD); } });
    const STATION_LEAN = { pos: P.lean.pos, look: P.lean.look };
    addItem({ id: "hose", label: "Upper hose", mesh: hoseHit, when: function () { return held && held.id === "thermo" && !thermoClipped; }, action: function () {
      held = null;
      enterStation(STATION_LEAN);
      const p0 = thermo.position.clone(), q0 = thermo.quaternion.clone();
      // Align the silver probe stem (+Z) directly along the upper radiator hose toward the hose clamp collar
      // while facing the dial (+Y) cleanly toward the lean camera so nothing juts out into open air.
      const hoseOrigin = V(P.hoseClip);
      const hoseAxis = V(P.valve).sub(hoseOrigin);
      if (hoseAxis.lengthSq() < 1e-5) hoseAxis.set(0.7, 0.08, 0.7);
      hoseAxis.normalize();
      const dialUp = V(P.lean.pos).sub(hoseOrigin).normalize();
      dialUp.y += 0.45;
      dialUp.addScaledVector(hoseAxis, -dialUp.dot(hoseAxis));
      if (dialUp.lengthSq() < 1e-5) dialUp.set(0, 1, 0);
      dialUp.normalize();
      const dialRight = new THREE.Vector3().crossVectors(dialUp, hoseAxis).normalize();
      const basis = new THREE.Matrix4().makeBasis(dialRight, dialUp, hoseAxis);
      const q1 = new THREE.Quaternion().setFromRotationMatrix(basis);
      const p1 = hoseOrigin.clone().addScaledVector(hoseAxis, -0.026).addScaledVector(dialUp, 0.015);
      tween(0.55, function (k) { const e = ease(k); thermo.position.lerpVectors(p0, p1, e); thermo.quaternion.slerpQuaternions(q0, q1, e); }, function () {
        burst(0.04, 0.09, "bandpass", 2200, 3);
        thermoClipped = true;
        doStep("thermo_clipped");
        thermoTarget = 41;
        timeLapse(10, 14, function () { doStep("idle_done"); say("p_still_cold"); after(2.2, leaveStation); });
      });
    } });

    addItem({ id: "switch", label: "Light switch", mesh: swHit, when: function () { return S.done.engine_off; }, action: function () { setRoomLight(!S.flags.lightOn); } });
    addItem({ id: "flash", label: "UV flashlight", mesh: fb, when: function () { return S.done.engine_off && !(held && held.id === "flash"); }, action: function () { take("flash", flash, FLASH_HOLD); after(0.5, function () { setUv(true); }); } });

    // =====================================================================
    // Wall schematic continuity (wall_chart_1 hidden until sketch_done)
    // =====================================================================
    const wallSchematicPatches = [];
    let wallSchematicScanned = false;
    let wallSchematicShown = true;
    function scanWallSchematicBatches() {
      if (wallSchematicScanned) return;
      wallSchematicScanned = true;
      const v = new THREE.Vector3();
      scene.traverse(function (o) {
        if (!o.isMesh || !o.geometry) return;
        if (o.name !== "static_batch_Mat_Wall_Charts" && o.name !== "static_batch_Mat_Cast_Iron") return;
        const idx = o.geometry.index;
        const pos = o.geometry.attributes && o.geometry.attributes.position;
        if (!idx || !pos) return;
        o.updateWorldMatrix(true, true);
        const triCount = Math.floor(idx.count / 3);
        const keep = [];
        let omitted = 0;
        for (let t = 0; t < triCount; t++) {
          const i0 = idx.getX(t * 3), i1 = idx.getX(t * 3 + 1), i2 = idx.getX(t * 3 + 2);
          let cx = 0, cy = 0, cz = 0;
          [i0, i1, i2].forEach(function (vi) {
            v.fromBufferAttribute(pos, vi).applyMatrix4(o.matrixWorld);
            cx += v.x; cy += v.y; cz += v.z;
          });
          cx /= 3; cy /= 3; cz /= 3;
          // ThermoLock-82 coolant schematic and its frame sit above the phone at x[-0.32, 0.32], y[2.00, 2.50], z[-3.15, -3.116].
          if (cx > -0.32 && cx < 0.32 && cy > 2.00 && cy < 2.50 && cz > -3.15 && cz < -3.116) {
            omitted++;
          } else {
            keep.push(i0, i1, i2);
          }
        }
        if (omitted > 0) {
          const Arr = idx.array.constructor;
          const hiddenIdx = new THREE.BufferAttribute(new Arr(keep), 1);
          wallSchematicPatches.push({ mesh: o, fullIndex: idx, hiddenIndex: hiddenIdx });
        }
      });
    }
    function syncWallSchematic(forceShow) {
      const show = !!forceShow || !active || !!(S && S.done && S.done.sketch_done);
      wallSchematicShown = show;
      const chartNode = scene.getObjectByName("wall_chart_1");
      if (chartNode) chartNode.visible = show;
      const prints = ctx.root && ctx.root.getObjectByName ? ctx.root.getObjectByName("bench_blueprints") : null;
      if (prints) prints.visible = show;
      scanWallSchematicBatches();
      for (let i = 0; i < wallSchematicPatches.length; i++) {
        const p = wallSchematicPatches[i];
        p.mesh.geometry.setIndex(show ? p.fullIndex : p.hiddenIndex);
        if (p.mesh.geometry.index) p.mesh.geometry.index.needsUpdate = true;
      }
    }

    // =====================================================================
    // Living garage ambient motion and non-blocking micro-interactions
    // =====================================================================
    let localNoticeTimer = null;
    function microNotice(text) {
      if (!text) return;
      if (window.EPI_HUD && window.EPI_HUD.showNotice) {
        window.EPI_HUD.showNotice(text);
        return;
      }
      const el = typeof document !== "undefined" ? document.getElementById("noticeLine") : null;
      if (!el) return;
      el.textContent = String(text);
      el.classList.remove("hidden");
      if (localNoticeTimer) clearTimeout(localNoticeTimer);
      localNoticeTimer = setTimeout(function () { localNoticeTimer = null; el.classList.add("hidden"); }, Math.max(2400, String(text).length * 65));
    }

    const living = {
      bound: false,
      fanHead: null, fanHeadHome: 0, fanOscAxis: "y", fanBlades: null, fanBladesHomeRot: null, fanAxis: "x",
      fanMode: 1, fanSpeed: 12, fanOscPhase: 0,
      benchLampOn: true, benchLampLight: null, benchLampBase: null, benchLampBulbs: [],
      drawerNode: null, drawerHome: null, drawerSlideVec: null, drawerOpen: false, drawerK: 0, drawerTween: null,
      radioNode: null, radioOn: false, radioLight: null, radioGlowMats: [],
      photoNode: null,
      torqueChartHit: null
    };
    const canMicro = function () { return !held && !pour && !station; };
    function bindLivingProps() {
      if (living.bound) return;
      living.bound = true;

      // 1. Oscillating shop fan (prop_fan_head / prop_fan_blades, honors Iter 2C userData axes and falls back cleanly).
      living.fanHead = scene.getObjectByName("prop_fan_head");
      living.fanBlades = scene.getObjectByName("prop_fan_blades");
      const fanTarget = living.fanHead || living.fanBlades || scene.getObjectByName("prop_fan");
      if (living.fanHead) {
        const fhData = living.fanHead.userData || {};
        living.fanOscAxis = fhData.oscillateAxis || "y";
        living.fanHeadHome = typeof fhData.baseYawRad === "number" ? fhData.baseYawRad : living.fanHead.rotation[living.fanOscAxis];
      }
      if (living.fanBlades) {
        living.fanBladesHomeRot = living.fanBlades.rotation.clone();
        const fbData = living.fanBlades.userData || {};
        if (fbData.spinAxis === "x" || fbData.spinAxis === "y" || fbData.spinAxis === "z") {
          living.fanAxis = fbData.spinAxis;
        } else {
          const fbBox = new THREE.Box3().setFromObject(living.fanBlades);
          if (!fbBox.isEmpty()) {
            const sz = fbBox.getSize(new THREE.Vector3());
            if (sz.x <= sz.y && sz.x <= sz.z) living.fanAxis = "x";
            else if (sz.y <= sz.x && sz.y <= sz.z) living.fanAxis = "y";
            else living.fanAxis = "z";
          }
        }
      }
      if (fanTarget) {
        const FAN_LABELS = ["Off", "Low", "High"];
        addItem({
          id: "micro_fan",
          label: function () { return "Shop fan (" + FAN_LABELS[living.fanMode] + ")"; },
          mesh: fanTarget,
          reach: 2.5,
          when: canMicro,
          action: function () {
            living.fanMode = (living.fanMode + 1) % 3;
            blip(980 + living.fanMode * 140, 620, 0.035, 0.055, "square");
            burst(0.025, 0.03, "bandpass", 2800, 3);
            microNotice("Shop fan: " + FAN_LABELS[living.fanMode] + ".");
          }
        });
      }

      // 2. Workbench lamp (prop_lamp -> fixture_bench_lamp).
      const lampProp = scene.getObjectByName("prop_lamp");
      living.benchLampLight = scene.getObjectByName("fixture_bench_lamp");
      if (living.benchLampLight && living.benchLampLight.isLight) living.benchLampBase = living.benchLampLight.intensity;
      if (lampProp) {
        lampProp.traverse(function (o) {
          if (!o.isMesh || !o.material) return;
          const ms = Array.isArray(o.material) ? o.material : [o.material];
          ms.forEach(function (m) {
            if (m && m.emissive && m.emissiveIntensity > 0.05) {
              living.benchLampBulbs.push({ m: m, base: m.emissiveIntensity });
            }
          });
        });
        addItem({
          id: "micro_bench_lamp",
          label: function () { return living.benchLampOn ? "Workbench lamp (Off)" : "Workbench lamp (On)"; },
          mesh: lampProp,
          reach: 2.4,
          when: canMicro,
          action: function () {
            living.benchLampOn = !living.benchLampOn;
            if (ctx.garageLighting && typeof ctx.garageLighting.setBenchLamp === "function") {
              ctx.garageLighting.setBenchLamp(living.benchLampOn);
            } else if (living.benchLampLight) {
              const targetBase = living.benchLampOn ? (living.benchLampBase || 2.31) : 0;
              living.benchLampLight.intensity = targetBase * dimNow;
              for (let i = 0; i < dimTargets.length; i++) {
                if (dimTargets[i].o === living.benchLampLight && dimTargets[i].k === "intensity") dimTargets[i].v = targetBase;
              }
            }
            for (let i = 0; i < living.benchLampBulbs.length; i++) {
              const b = living.benchLampBulbs[i];
              b.m.emissiveIntensity = living.benchLampOn ? b.base * dimNow : 0;
            }
            if (ctx.audio && ctx.audio.playSfx) ctx.audio.playSfx("sfx_lamp_switch");
            else blip(1400, 820, 0.03, 0.05, "square");
            microNotice(living.benchLampOn ? "Workbench lamp on." : "Workbench lamp off.");
          }
        });
      }

      // 3. Red tool chest top drawer (red_tool_chest_drawer_0, honors pullAxis/pullMax or defaults to local +Z by 0.24 m).
      living.drawerNode = scene.getObjectByName("red_tool_chest_drawer_0");
      if (living.drawerNode) {
        living.drawerHome = living.drawerNode.position.clone();
        const drData = living.drawerNode.userData || {};
        const pullAxis = (drData.pullAxis === "x" || drData.pullAxis === "y" || drData.pullAxis === "z") ? drData.pullAxis : "z";
        const pullMax = typeof drData.pullMax === "number" ? drData.pullMax : 0.24;
        living.drawerSlideVec = new THREE.Vector3(
          pullAxis === "x" ? pullMax : 0,
          pullAxis === "y" ? pullMax : 0,
          pullAxis === "z" ? pullMax : 0
        );
        addItem({
          id: "micro_chest_drawer",
          label: function () { return living.drawerOpen ? "Close top drawer" : "Open top drawer"; },
          mesh: living.drawerNode,
          reach: 2.4,
          when: canMicro,
          action: function () {
            living.drawerOpen = !living.drawerOpen;
            const fromK = living.drawerK;
            const toK = living.drawerOpen ? 1 : 0;
            burst(0.18, 0.05, "bandpass", 1650, 2.2);
            blip(living.drawerOpen ? 340 : 420, living.drawerOpen ? 460 : 250, 0.06, 0.04, "triangle");
            tween(0.45, function (k) {
              living.drawerK = fromK + (toK - fromK) * ease(k);
              living.drawerNode.position.copy(living.drawerHome).addScaledVector(living.drawerSlideVec, living.drawerK);
            });
            microNotice(living.drawerOpen ? "Top drawer open." : "Top drawer closed.");
          }
        });
      }

      // 4. Shop radio (prop_shop_radio, defensive).
      living.radioNode = scene.getObjectByName("prop_shop_radio");
      if (living.radioNode) {
        const rb = new THREE.Box3().setFromObject(living.radioNode);
        const rc = rb.isEmpty() ? living.radioNode.getWorldPosition(new THREE.Vector3()) : rb.getCenter(new THREE.Vector3());
        living.radioLight = new THREE.PointLight(0xffa438, 0, 0.6, 2);
        living.radioLight.position.set(rc.x, rc.y + 0.03, rc.z + 0.12);
        living.radioLight.castShadow = false;
        scene.add(living.radioLight);
        living.radioNode.traverse(function (o) {
          if (!o.isMesh || !o.material) return;
          const ms = Array.isArray(o.material) ? o.material : [o.material];
          ms.forEach(function (m) {
            if (m && (m.name === "Mat_Radio_Dial" || /dial|face|glass|amber|glow/i.test(m.name || o.name || "")) && m.emissive) {
              living.radioGlowMats.push({ m: m, color: m.emissive.clone(), base: m.emissiveIntensity });
            }
          });
        });
        addItem({
          id: "micro_radio",
          label: function () { return living.radioOn ? "Shop radio (Off)" : "Shop radio (On)"; },
          mesh: living.radioNode,
          reach: 2.5,
          when: canMicro,
          action: function () {
            living.radioOn = !living.radioOn;
            const fromI = living.radioLight.intensity;
            const toI = living.radioOn ? 0.32 : 0;
            tween(0.25, function (k) { living.radioLight.intensity = fromI + (toI - fromI) * ease(k); });
            for (let i = 0; i < living.radioGlowMats.length; i++) {
              const g = living.radioGlowMats[i];
              if (living.radioOn) { g.m.emissive.setHex(0xff9c30); g.m.emissiveIntensity = 0.65; }
              else { g.m.emissive.copy(g.color); g.m.emissiveIntensity = g.base; }
            }
            blip(1680, 940, 0.03, 0.04, "square");
            if (living.radioOn) burst(0.09, 0.035, "bandpass", 2400, 1.8, 0.03);
            microNotice(living.radioOn ? "AM 950: Lake effect flurries by Tuesday." : "Radio off.");
          }
        });
      }

      // 5. Family photo (prop_family_photo or shelf_family_photo).
      living.photoNode = scene.getObjectByName("prop_family_photo") || scene.getObjectByName("shelf_family_photo");
      if (living.photoNode) {
        addItem({
          id: "micro_family_photo",
          label: "Family photo",
          mesh: living.photoNode,
          reach: 2.4,
          when: canMicro,
          action: function () {
            blip(320, 180, 0.03, 0.03, "triangle");
            microNotice("Framing photo from the lake cabin, summer of '94.");
          }
        });
      }

      // 6. Metric fastener torque chart (wall_chart_0).
      const chart0 = scene.getObjectByName("wall_chart_0");
      if (chart0) {
        chart0.updateWorldMatrix(true, true);
        const cb = new THREE.Box3().setFromObject(chart0);
        if (!cb.isEmpty()) {
          const cCenter = cb.getCenter(new THREE.Vector3());
          const cSize = cb.getSize(new THREE.Vector3());
          living.torqueChartHit = new THREE.Mesh(
            own(new THREE.BoxGeometry(Math.max(0.2, cSize.x), Math.max(0.2, cSize.y), 0.06)),
            own(new THREE.MeshBasicMaterial({ visible: false }))
          );
          living.torqueChartHit.position.set(cCenter.x, cCenter.y, cCenter.z + 0.02);
          group.add(living.torqueChartHit);
          addItem({
            id: "micro_torque_chart",
            label: "Torque chart",
            mesh: living.torqueChartHit,
            reach: 2.4,
            when: canMicro,
            action: function () {
              burst(0.05, 0.025, "highpass", 2600, 0.8);
              microNotice("Metric fastener torque chart: M8 flange bolts 12 N-m, two passes.");
            }
          });
        }
      }
    }

    function tickLiving(dt) {
      if (!living.bound) bindLivingProps();
      if (living.fanBlades || living.fanHead) {
        const targetSpeed = living.fanMode === 0 ? 0 : (living.fanMode === 1 ? 14 : 28);
        living.fanSpeed += (targetSpeed - living.fanSpeed) * Math.min(1, dt * 3.2);
        if (living.fanBlades && living.fanSpeed > 0.01) {
          living.fanBlades.rotation[living.fanAxis] += living.fanSpeed * dt;
        }
        if (living.fanHead && living.fanMode > 0) {
          living.fanOscPhase += dt * (living.fanMode === 2 ? 0.9 : 0.52);
          living.fanHead.rotation[living.fanOscAxis] = living.fanHeadHome + Math.sin(living.fanOscPhase) * 0.42;
        }
      }
    }

    // Dim non-exempt heat-shimmer sprites during dark UV mode so stage 2 white haze never renders sawtooth streaks across the valve cover.
    function syncDarkRoomSprites() {
      for (let i = 0; i < group.children.length; i++) {
        const ch = group.children[i];
        if (!ch.isSprite || !ch.material || !ch.material.userData || ch.material.userData.act1NoDim !== false) continue;
        if (dimNow < 0.12) {
          ch.visible = false;
        } else {
          ch.visible = true;
          if (dimNow < 0.99) ch.material.opacity *= dimNow;
        }
      }
    }

    // =====================================================================
    // Frame update
    // =====================================================================
    function update(dt, elapsed) {
      if (!active) return;
      now += dt;
      tickTweens(dt);
      tickDrag(dt);
      tickHeld(dt);
      tickDrip(dt);
      tickClock(dt, elapsed);
      tickEngine(dt, elapsed);
      tickUv(dt);
      tickLiving(dt);
      for (let i = 0; i < tickers.length; i++) tickers[i](dt, elapsed);
      syncDarkRoomSprites();
      tickVoice();
      tickLook(dt);
      tickQuiet();
      thermoTemp += (thermoTarget - thermoTemp) * Math.min(1, dt * (lapse ? 0.32 : 0.02));
      tNeedle.rotation.y = -dialAngle(thermoTemp);
      syncInteractables();
      tickHint();
    }

    function begin() {
      let st = ctx.getState();
      // The prologue (act1_prologue.js) has its own runtime; the game calls begin() again at its hand-off.
      if (st.phase === "prologue") return;
      if (!st.act1) { const r = SIM.startDiscovery(st); if (!r.ok) return; st = r.state; ctx.setState(st); }
      S = st.act1;
      clockShown = st.clockMin;
      active = true;
      now = 0; lastProgressAt = 0;
      syncWallSchematic(false);
      bindLivingProps();
      syncDocReadClass();
      if (ctx.applyTimeOfDay) ctx.applyTimeOfDay(true);
      const fromPrologue = st.prologue && st.prologue.phase === "done";
      after(0.9, function () { say(fromPrologue ? "n_open_pro" : "n_open"); });
    }

    function dispose() {
      active = false;
      setCloseUpClass(false);
      syncDocReadClass();
      if (localNoticeTimer) { clearTimeout(localNoticeTimer); localNoticeTimer = null; }
      if (window.EPI_HUD && window.EPI_HUD.clearNotice) window.EPI_HUD.clearNotice();
      hud("setCinematic", false);
      syncWallSchematic(true);
      if (resTankNode && resTankSaved) {
        resTankNode.renderOrder = resTankSaved.renderOrder;
        if (resTankNode.material && !Array.isArray(resTankNode.material) && resTankSaved.depthWrite !== undefined) {
          resTankNode.material.depthWrite = resTankSaved.depthWrite;
        }
      }
      if (living.fanHead) living.fanHead.rotation[living.fanOscAxis] = living.fanHeadHome;
      if (living.fanBlades && living.fanBladesHomeRot) living.fanBlades.rotation.copy(living.fanBladesHomeRot);
      if (living.drawerNode && living.drawerHome) living.drawerNode.position.copy(living.drawerHome);
      if (living.benchLampLight && living.benchLampBase != null) living.benchLampLight.intensity = living.benchLampBase;
      for (let i = 0; i < living.benchLampBulbs.length; i++) living.benchLampBulbs[i].m.emissiveIntensity = living.benchLampBulbs[i].base;
      if (living.radioLight) scene.remove(living.radioLight);
      for (let i = 0; i < living.radioGlowMats.length; i++) {
        living.radioGlowMats[i].m.emissive.copy(living.radioGlowMats[i].color);
        living.radioGlowMats[i].m.emissiveIntensity = living.radioGlowMats[i].base;
      }
      for (let i = 0; i < splashes.length; i++) {
        group.remove(splashes[i].m);
      }
      splashes.length = 0;
      hiddenNodes.forEach(function (o) { o.visible = true; });
      syncInteractables();
      Object.keys(loops).forEach(function (n) { setLoop(n, 0); });
      listeners.forEach(function (l) { l[0].removeEventListener(l[1], l[2]); });
      scene.remove(group); scene.remove(uvSpot); scene.remove(uvSpot.target); scene.remove(daySpill); scene.remove(daySpill.target); scene.remove(dayFill); scene.remove(lampL); scene.remove(lampR);
      disposers.forEach(function (fn) { try { fn(); } catch (_) {} });
      disposables.forEach(function (d) { if (d && d.dispose) d.dispose(); });
      if (ac) { try { ac.close(); } catch (_) {} ac = null; }
    }

    function scanBay(matPart) {
      const rc = new THREE.Raycaster(); const out = [];
      for (let x = -2.1; x <= -0.8; x += 0.02) for (let z = -1.9; z <= -1.02; z += 0.02) {
        rc.set(new THREE.Vector3(x, 1.25, z - 0.3), new THREE.Vector3(0, -1, 0.3).normalize());
        const h = rc.intersectObject(carNode, true)[0];
        if (h && h.object.material && String(h.object.material.name).indexOf(matPart) !== -1) out.push([+h.point.x.toFixed(2), +h.point.y.toFixed(3), +h.point.z.toFixed(2)]);
      }
      return out;
    }
    const rcDebug = new THREE.Raycaster(); rcDebug.camera = camera;
    // A debug hit counts only if it is a drawn, solid mesh: every ancestor visible, the material visible, not an additive glow.
    function seenHit(h) {
      if (!h.object.isMesh || !h.object.material || h.object.material.visible === false) return false;
      if (h.object.material.blending === THREE.AdditiveBlending || h.object.material.colorWrite === false) return false; // glows and depth-only proxies are not surfaces
      for (let o = h.object; o; o = o.parent) if (!o.visible) return false;
      return true;
    }
    const debug = {
      state: function () { return JSON.parse(JSON.stringify(S)); },
      voiceLog: function () { return voiceLog.slice(); },
      objective: function () { return STORY.getObjective(S); },
      held: function () { return held ? held.id : null; },
      station: function () { return station ? { k: station.k, dir: station.dir } : null; },
      busy: function () { return tweens.length; },
      drip: function () { return { phase: dripState.phase, t: +dripState.t.toFixed(3), y: +drop.position.y.toFixed(4), period: dripState.period, landed: dripState.landed, ringT: +dripState.ringT.toFixed(3) }; },
      setDripMidFall: function () { dripState.phase = "fall"; dripState.y = P.cardboard[1] + 0.098; dripState.vy = -0.04; drop.position.set(P.drip[0], dripState.y, P.drip[2]); drop.scale.set(1.05, 1.62, 1.05); dripState.ringT = 0.22; dripRing.visible = true; dripRing2.visible = true; return true; },
      use: function (id) { const it = items.find(function (x) { return x.id === id; }); if (!it) return "no_item"; if (it.when && !it.when()) return "not_available"; it.action(); return "ok"; },
      hold: function (on) { holding = !!on; },
      nudge: function (dx, dy) { dragDx += dx || 0; dragDy += dy || 0; },
      leave: leaveStation,
      aim: function (x, y, z) { const fp = ctx.getFp(); const dx = x - fp.x, dy = y - (fp.eyeY || 1.66), dz = z - fp.z; ctx.setFp(fp.x, fp.z, Math.atan2(-dx, -dz), Math.atan2(dy, Math.hypot(dx, dz))); },
      thermo: function () { return thermoTemp; },
      clock: function () { return STORY.formatClock(clockShown); },
      clockSec: function () { return hSec.rotation.z; },
      living: function () {
        return {
          fanMode: living.fanMode,
          benchLampOn: living.benchLampOn,
          drawerOpen: living.drawerOpen,
          radioOn: living.radioOn,
          wallSchematicShown: wallSchematicShown,
          dripPhase: dripState.phase,
          dripLanded: dripState.landed
        };
      },
      // Where the UV cone points and how close the dye trail and the stain are to it (angle in radians).
      uvProbe: function () {
        const r = function (v) { return [v.x, v.y, v.z].map(function (x) { return Math.round(x * 1000) / 1000; }); };
        const off = function (p) { const d = p.clone().sub(uvUniforms.uPos.value); return { d: Math.round(d.length() * 100) / 100, a: Math.round(Math.acos(Math.min(1, d.normalize().dot(uvUniforms.uDir.value))) * 100) / 100 }; };
        const sg = new THREE.Vector3(); stainGlow.getWorldPosition(sg);
        return { pos: r(uvUniforms.uPos.value), dir: r(uvUniforms.uDir.value), half: Math.round(Math.acos(uvUniforms.uCos.value) * 100) / 100, trail: trail.length,
          trail0: trail.length ? off(trail[0].position.clone()) : null, trailLast: trail.length ? off(trail[trail.length - 1].position.clone()) : null, stain: off(sg), stainPos: r(sg) };
      },
      P: P, scanBay: scanBay, root: function () { return ctx.root; }, scene: function () { return scene; },
      find: function (re) {
        const rx = new RegExp(re, "i"); const out = [];
        ctx.root.traverse(function (o) {
          if (!rx.test(o.name)) return;
          const b = new THREE.Box3().setFromObject(o);
          if (b.isEmpty()) return;
          const r = function (v) { return [+v.x.toFixed(3), +v.y.toFixed(3), +v.z.toFixed(3)]; };
          out.push({ n: o.name, min: r(b.min), max: r(b.max) });
        });
        return out.slice(0, 80);
      },
      pick: function (o, d) {
        rcDebug.set(new THREE.Vector3(o[0], o[1], o[2]), new THREE.Vector3(d[0], d[1], d[2]).normalize());
        const h = rcDebug.intersectObject(scene, true).filter(seenHit)[0];
        if (!h) return null;
        return { p: [+h.point.x.toFixed(3), +h.point.y.toFixed(3), +h.point.z.toFixed(3)], o: h.object.name, parent: h.object.parent && h.object.parent.name, m: h.object.material && h.object.material.name, type: h.object.geometry && h.object.geometry.type, geo: h.object.geometry && h.object.geometry.parameters, mt: h.object.material && h.object.material.type, color: h.object.material && h.object.material.color && h.object.material.color.getHexString(), mine: (function () { for (let o = h.object; o; o = o.parent) if (o === group) return true; return false; })(), pos: h.object.getWorldPosition(new THREE.Vector3()).toArray().map(function (v) { return +v.toFixed(3); }) };
      },
      // Every light that is on: name, color, intensity and world position (lookdev checks from proof scripts).
      lights: function () {
        const out = [];
        scene.traverse(function (o) {
          if (!o.isLight || !(o.intensity > 0) || !o.visible) return;
          const p = o.getWorldPosition(new THREE.Vector3());
          out.push({ n: o.name || o.type, c: o.color.getHexString(), i: +o.intensity.toFixed(2), p: [+p.x.toFixed(2), +p.y.toFixed(2), +p.z.toFixed(2)], uv: o === uvSpot });
        });
        return out;
      },
      // Sets properties on every material whose name contains matName (lookdev checks from proof scripts).
      setMat: function (matName, props) {
        let n = 0;
        scene.traverse(function (o) {
          const ms = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
          ms.forEach(function (m) { if (m.name && m.name.indexOf(matName) !== -1) { Object.assign(m, props); m.needsUpdate = true; n++; } });
        });
        return n;
      },
      pickScreen: function (nx, ny) {
        rcDebug.setFromCamera(new THREE.Vector2(nx * 2 - 1, -(ny * 2 - 1)), camera);
        const h = rcDebug.intersectObject(scene, true).filter(seenHit)[0];
        if (!h) return null;
        return { p: [+h.point.x.toFixed(3), +h.point.y.toFixed(3), +h.point.z.toFixed(3)], o: h.object.name, parent: h.object.parent && h.object.parent.name, m: h.object.material && h.object.material.name, type: h.object.geometry && h.object.geometry.type, geo: h.object.geometry && h.object.geometry.parameters, mt: h.object.material && h.object.material.type, color: h.object.material && h.object.material.color && h.object.material.color.getHexString(), mine: (function () { for (let o = h.object; o; o = o.parent) if (o === group) return true; return false; })(), pos: h.object.getWorldPosition(new THREE.Vector3()).toArray().map(function (v) { return +v.toFixed(3); }) };
      }
    };

    // ---------- Later stages (act1_stage2.js, ...) build on this kit ----------
    const tickers = [];
    const disposers = [];
    const handTargetProviders = [];
    const kit = {
      THREE: THREE, ctx: ctx, scene: scene, camera: camera, group: group, P: P, V: V,
      own: own, onDispose: function (fn) { disposers.push(fn); }, storyMat: storyMat, ease: ease, tween: tween, after: after, rnd: rnd, canvasTex: canvasTex, mat: mat, mesh: mesh,
      blip: blip, burst: burst, setLoop: setLoop, distGain: distGain,
      addItem: addItem, take: take, putDown: putDown, setRest: setRest, setHeldPose: setHeldPose,
      enterStation: enterStation, leaveStation: leaveStation,
      setDrag: function (def) { activeDrag = def; dragDx = 0; dragDy = 0; },
      clearDrag: function () { activeDrag = null; },
      say: say, sayAlternate: sayAlternate, doStep: doStep, timeLapse: timeLapse, uvMaterial: uvMaterial,
      onTick: function (fn) { tickers.push(fn); },
      registerHandTarget: function (fn) { handTargetProviders.push(fn); },
      progress: function () { lastProgressAt = now; },
      S: function () { return S; }, held: function () { return held; }, station: function () { return station; },
      holding: function () { return holding; }, now: function () { return now; },
      valve: valve, valveParts: valveParts, cardboard: cardboard, coolantMat: coolantMat, crackGlow: crackGlow, runGlow: runGlow,
      setReservoirLevel: function (k) { levelK = k; applyLevel(); }, reservoirLevel: function () { return levelK; },
      // Height of the garage model's surface under (x, z), so props sit on what is really there.
      surfaceY: function (x, z, from) {
        rcDebug.set(new THREE.Vector3(x, from || 2.0, z), new THREE.Vector3(0, -1, 0));
        const h = rcDebug.intersectObject(ctx.root, true)[0];
        return h ? h.point.y : 0;
      },
      SIM: SIM, hud: hud, line: playLine, anchor: anchor,
      debug: debug
    };
    (window.EPIPHANY_ACT1.stages || []).forEach(function (fn) { fn(kit); });

    function isActive() { return active; }
    function getHandTarget() {
      if (!active && !held) return null;
      for (let i = 0; i < handTargetProviders.length; i++) {
        const t = handTargetProviders[i]();
        if (t) return t;
      }
      return null;
    }
    // Wayfinding (act1_wayfind.js) for the garage start: the cardboard under the car, with David's hint as the text.
    function wayTarget() {
      if (!isActive() || S.done.cardboard_out) return null;
      const h = STORY.getHint(S);
      return { key: "garage:cardboard", obj: cardSheet, place: "Under the car", hint: h ? h.text : null };
    }
    return { isActive: isActive, begin: begin, update: update, cameraOverride: cameraOverride, focusDistance: focusDistance, heldFocus: heldFocus, stationTarget: stationTarget, wayTarget: wayTarget, getHandTarget: getHandTarget, dispose: dispose, debug: debug };
  }

  function computeHeldFocus(h) {
    if (!h || !h.pose || !h.pose.read || !h.pose.pos) return 0;
    const baseDist = Math.hypot(h.pose.pos[0], h.pose.pos[1], h.pose.pos[2]);
    // Close-up hand-pinched valve parts pull focus immediately (no 0.27s k<0.6 lag) and center the focal plane
    // across the pinching thumb/index fingertips and brass barrel while softly blurring the garage background.
    if (h.id === "core" || h.id === "spring" || h.id === "top_half") {
      return Math.max(0.28, +(baseDist - 0.008).toFixed(4));
    }
    if ((h.k || 0) < 0.25) return 0;
    return baseDist;
  }

  window.EPIPHANY_ACT1 = { enabled: enabled, create: create, computeHeldFocus: computeHeldFocus, rt: null, stages: [], addStage: function (fn) { this.stages.push(fn); } };
})();
