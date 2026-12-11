/* Epiphany prologue, "Friday": the layoff at Halvorsen Stamping, played before the discovery (ACT1_STORY.md
 * section 14). Its own small runtime (window.EPIPHANY_PROLOGUE.create), because the garage and the discovery
 * runtime load only after it; it draws in the game's own scene and FP camera.
 * The lot and the entrance are epi-plant's (plant_3d.js, through __EPIPHANY__.plant); the press floor and the office
 * are epi-logic's stand-ins (prologue_standins.js) until epi-plant builds them. Both mount as { collision, spawn,
 * nodes, dispose } with the same node names. The player walks
 * with FP.setSpace and sits with FP.sitIn. The drive home is in the real car, on epi-plant's road east of the morning
 * lot, to the red light.
 * On by default (SIM.isPrologueEnabled()); localStorage epiphany_dev_prologue = "0" turns it off.
 */
(function () {
  "use strict";

  // Every space mounts through game.html's __EPIPHANY__.plant, which also calls FP.setSpace: epi-plant's model where
  // plant_3d.js has one, epi-logic's stand-in otherwise.
  // The drive home: cruise, then brake to the stop line at the red light (meters, seconds).
  const CRUISE = 14, CRUISE_SEC = 14, BRAKE_SEC = 4;
  const PRESS_N = 6;

  // Saturday in the garage: Friday's grocery bag (thermos and photo) on the floor by the bench, after a played prologue.
  if (window.EPIPHANY_ACT1) window.EPIPHANY_ACT1.addStage(function (K) {
    const THREE = K.THREE;
    const bag = new THREE.Group(); K.group.add(bag);
    const part = function (w, h, d, color, x, y, z, opts) { const m = K.mesh(new THREE.BoxGeometry(w, h, d), K.mat(Object.assign({ color: color, roughness: 0.95 }, opts || {})), bag); m.position.set(x, y, z); };
    part(0.3, 0.32, 0.16, 0xc8b48a, 0, 0.16, 0);
    part(0.07, 0.1, 0.07, 0x2f6b4c, 0.05, 0.36, 0.02, { metalness: 0.6, roughness: 0.35 });
    const at = [K.anchor.bench[0] + 0.85, -2.05];
    bag.position.set(at[0], K.surfaceY(at[0], at[1]), at[1]); bag.rotation.y = 0.4;
    K.onTick(function () { const st = K.ctx.getState(); bag.visible = !!(st.prologue && st.prologue.phase === "done"); });
  });

  // ctx: { THREE, scene, camera, audio (AudioMgr), interactables, getState, setState, onHandOff }.
  // The game creates it when the state enters the prologue and calls update(dt, elapsed) every frame.
  function create(ctx) {
    const THREE = ctx.THREE, SIM = window.EPIPHANY_SIM;
    // ---------- A small kit: tweens on game time, owned meshes, E targets, lines ----------
    const owned = [];
    const own = function (x) { owned.push(x); return x; };
    const mat = function (o) { return own(new THREE.MeshStandardMaterial(o)); };
    const mesh = function (geo, m, parent) { const x = new THREE.Mesh(own(geo), m); x.castShadow = true; x.receiveShadow = true; if (parent) parent.add(x); return x; };
    const ease = function (k) { return k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2; };
    let tweens = [];
    const tween = function (dur, fn, done) { const t = { t: 0, dur: Math.max(0.0001, dur), fn: fn, done: done }; tweens.push(t); fn(0); return t; };
    const after = function (sec, fn) { tween(sec, function () {}, fn); };
    const canvasTex = function (w, h, draw) { const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d"), w, h); const t = own(new THREE.CanvasTexture(c)); t.colorSpace = THREE.SRGBColorSpace; return t; };
    const voiceLog = [];
    let lastLineAt = -1e9, runT = 0;
    const tickers = [];
    const items = [];
    let alive = true;
    const K = {
      THREE: THREE, ctx: ctx, SIM: SIM, mesh: mesh, mat: mat, after: after, tween: tween, ease: ease, canvasTex: canvasTex,
      scene: ctx.scene, camera: ctx.camera, debug: {},
      blip: function () { if (ctx.audio && ctx.audio.playSfx) ctx.audio.playSfx("sfx_order_chime"); },
      burst: function () {},
      // Plays a story line through the audio engine; returns what the engine returns (false: a thought could not start).
      line: function (id, opts) {
        const line = STORY.LINES[id]; let r = false;
        if (line.kind === "p" && ctx.audio && ctx.audio.playThought) r = ctx.audio.playThought(id, line.text, opts);
        else if (ctx.audio && ctx.audio.playVoice) r = ctx.audio.playVoice(id, line.speaker || (line.kind === "n" ? "Narrator" : ""), line.text, opts);
        if (r !== false) { voiceLog.push(id); lastLineAt = runT; }
        return r;
      },
      addItem: function (def) { items.push(def); return def; },
      isPrologue: function () { return alive && ctx.getState().phase === "prologue"; },
      onTick: function (fn) { tickers.push(fn); }
    };
    const STORY = window.EPIPHANY_ACT1_STORY;
    const FP = function () { return window.__EPIPHANY__ && window.__EPIPHANY__.fp; };
    const box = function (w, h, d, color, x, y, z, parent, opts) {
      const mt = mat(Object.assign({ color: color, roughness: 0.85 }, opts || {})); mt.name = "act1_prologue";
      const m = mesh(new THREE.BoxGeometry(w, h, d), mt, parent);
      m.position.set(x, y, z); return m;
    };

    // ---------- Fade to black for the cuts ----------
    const fade = document.createElement("div");
    fade.style.cssText = "position:fixed;inset:0;background:#000;opacity:0;pointer-events:none;transition:opacity 0.9s;z-index:40";
    document.body.appendChild(fade);
    function fadeOut(then) { fade.style.opacity = "1"; after(1.1, then); }
    function fadeIn() { fade.style.opacity = "0"; }

    // ---------- Spaces ----------
    let space = null; // { id, mount, props }
    const local = {};
    // Names the stand-ins use that epi-plant's real models spell differently (or do not have): the nearest equivalent.
    const FALLBACK = {
      plant_entrance_time_clock: "plant_entrance_time_clock_display",
      plant_floor_out_conveyor: "plant_floor_conveyor_end",
      plant_floor_office_desk: "plant_floor_envelope" // the envelope lies on the desk
    };
    function node(name) { const n = space && space.mount.nodes; return n ? n[name] || (FALLBACK[name] && n[FALLBACK[name]]) || null : null; }
    function wp(name) { const o = node(name); const v = new THREE.Vector3(); if (o) o.getWorldPosition(v); return v; }
    function yawTo(from, to) { return Math.atan2(-(to.x - from.x), -(to.z - from.z)); }
    const PLANT = function () { return window.__EPIPHANY__ && window.__EPIPHANY__.plant; };
    function leaveSpace() {
      if (!space) return;
      if (space.plant) PLANT().exit(); else space.mount.dispose();
      K.scene.remove(space.props);
      Object.keys(hits).forEach(function (k) { delete hits[k]; });
      space = null;
    }
    // Mounts a space (asynchronously for epi-plant's real ones), builds its props, then calls then().
    let loading = 0;
    function enterSpace(id, then, opts) {
      leaveSpace();
      const ticket = ++loading, g = gen;
      // plant: mounted through __EPIPHANY__.plant (exit through it); real: epi-plant's model, not epi-logic's stand-in.
      const ready = function (m, plant) {
        if (ticket !== loading) { if (plant) PLANT().exit(); else m.dispose(); return; }
        const props = new THREE.Group(); props.name = "prologue_props_" + id; K.scene.add(props);
        space = { id: id, mount: m, props: props, plant: plant, real: plant && !m.standIn, at: runT };
        if (!plant) FP().setSpace({ collision: m.collision, spawn: m.spawn });
        try { BUILD[id](props); } catch (e) { console.error("[prologue] building " + id + ": " + (e && e.stack || e)); }
        if (then && g === gen) then();
      };
      // The game's space table mounts epi-plant's model where plant_3d.js has one, and the stand-in otherwise.
      if (PLANT()) {
        PLANT().enter(id, { timeOfDay: (opts && opts.timeOfDay) || "night" }).then(function (h) { if (h) ready(h, true); }).catch(function (e) { console.error("[prologue] " + id + " failed to mount: " + (e && e.stack || e)); });
      } else ready(window.EPIPHANY_PROLOGUE_STANDINS.mount(id, { THREE: THREE, scene: K.scene }), false);
    }
    // An invisible E target covering a node's meshes (or several nodes') in world space, padded by pad meters; null
    // if none has a mesh.
    function hitOn(props, name, pad) {
      const bb = new THREE.Box3();
      [].concat(name).forEach(function (n) { const o = node(n); if (o && meshUnder(o)) { o.updateWorldMatrix(true, true); bb.expandByObject(o); } });
      if (bb.isEmpty()) return null;
      bb.expandByScalar(pad);
      const size = bb.getSize(new THREE.Vector3()), c = bb.getCenter(new THREE.Vector3());
      const hb = box(size.x, size.y, size.z, 0x000000, c.x, c.y, c.z, props); hb.material.visible = false; hb.castShadow = false;
      return hb;
    }
    // An invisible E target at a node, offset, sized w x h x d.
    function hitAt(props, name, w, h, d, dy) {
      const hb = box(w, h, d, 0x000000, 0, dy || 0, 0, props); hb.material.visible = false;
      hb.castShadow = false; hb.position.add(wp(name));
      return hb;
    }
    const hits = {}; // anchor name -> the hit mesh in the current space
    function meshUnder(o) { let m = null; if (o) o.traverse(function (c) { if (!m && c.isMesh) m = c; }); return m; }

    const BUILD = {
      plant_lot: function (props) {
        local.lotSeat = node("plant_lot_player_seat");
        // PR04: the whole door and its frame (the hinge node sits at the floor, so a box there covered only the
        // lower half); a stand-in's empty node gets a door-sized box raised off the ground.
        hits.plant_lot_entrance_door = hitOn(props, ["plant_lot_entrance_door", "plant_lot_door_frame"], 0.15) || hitAt(props, "plant_lot_entrance_door", 1.4, 2.2, 0.4, 1.1);
        // The car's own driver door panel (padded), so the prompt shows wherever the player stands at the door.
        hits.plant_lot_car_door = hitOn(props, "car_door_fl", 0.15) || hitAt(props, "plant_lot_car_door", 0.3, 1.0, 1.2);
      },
      plant_entrance: function (props) {
        // The display and the flyer are meshes in epi-plant's model (UVs 0..1); empty anchors in a stand-in.
        const disp = meshUnder(node("plant_entrance_time_clock_display"));
        // glTF UVs want flipY false; the stand-in's plane keeps the canvas default.
        if (disp) { clockTex.flipY = false; clockTex.needsUpdate = true; disp.material = new THREE.MeshBasicMaterial({ map: clockTex, toneMapped: false }); }
        else { const c = wp("plant_entrance_time_clock_display"); const f = mesh(new THREE.PlaneGeometry(0.13, 0.05), new THREE.MeshBasicMaterial({ map: clockTex }), props); f.position.set(c.x, c.y, c.z + 0.01); }
        drawClock();
        const fm = meshUnder(node("plant_entrance_flyer"));
        if (fm) { flyerTex.flipY = false; flyerTex.needsUpdate = true; fm.material = mat({ map: flyerTex, roughness: 0.9 }); local.flyer = fm; }
        else { const fl = wp("plant_entrance_flyer"); const paper = mesh(new THREE.PlaneGeometry(0.22, 0.28), mat({ map: flyerTex, roughness: 0.9 }), props); paper.position.set(fl.x, fl.y, fl.z + 0.01); local.flyer = paper; }
        // The locker door: epi-plant's pivot turns by userData.openDeg; a stand-in gets a door of ours.
        const lk = node("plant_entrance_locker");
        if (lk && meshUnder(lk) && lk.userData.openDeg !== undefined && !lk.isMesh) { local.lockerPivot = lk; local.lockerOpen = lk.userData.openDeg * Math.PI / 180; }
        else {
          const lkp = wp("plant_entrance_locker");
          const pivot = new THREE.Group(); pivot.position.set(lkp.x - 0.3, lkp.y, lkp.z - 0.285); props.add(pivot);
          box(0.58, 1.76, 0.03, 0x60728a, 0.29, 0, 0, pivot, { metalness: 0.6, roughness: 0.4 });
          local.lockerPivot = pivot; local.lockerOpen = -1.6;
          const l = new THREE.PointLight(0xf2f4ff, 10, 9, 2); l.position.set(lkp.x + 2, 2.8, lkp.z - 1.2); props.add(l); // stand-ins have no lights of their own
        }
        local.lockerHome = local.lockerPivot.rotation.y;
        // E targets on the things themselves (their world bounds, padded so the face is within reach of where the
        // player can stand); a stand-in's empty node gets a box raised off the floor.
        hits.plant_entrance_time_clock = hitOn(props, "plant_entrance_time_clock", 0.12) || hitAt(props, "plant_entrance_time_clock", 0.4, 0.5, 0.4, 1.4);
        hits.plant_entrance_locker = hitOn(props, "plant_entrance_locker", 0.25) || hitAt(props, "plant_entrance_locker", 0.7, 1.8, 0.7, 0.9);
      },
      plant_floor: function (props) {
        const M = space.mount, real = space.real;
        // The out-conveyor: brackets ride from the part spawn toward the conveyor's end (the stand-in has only its end).
        const conv = wp("plant_floor_out_conveyor"), tub = wp("plant_floor_tub");
        const end = node("plant_floor_conveyor_end") ? wp("plant_floor_conveyor_end") : conv.clone().add(new THREE.Vector3(-0.1, 0.92 - conv.y, -0.05));
        const from = node("plant_floor_part_spawn") ? wp("plant_floor_part_spawn") : end.clone().add(new THREE.Vector3(-1.6, 0, 0));
        local.convEnd = end; local.convDir = end.clone().sub(from).setY(0).normalize();
        local.conveyor = [];
        for (let i = 0; i < 5; i++) { const b = mesh(bracketGeo.clone(), bracketMat, props); b.position.copy(end).addScaledVector(local.convDir, -(4 - i) * 0.4 - 0.1); b.position.y = end.y + 0.02; local.conveyor.push(b); }
        // A tub more than 4 m from the line is a misplaced node: put the brackets beside the station instead.
        local.tubPos = tub.distanceTo(end) < 4 ? tub : wp("plant_floor_station").add(new THREE.Vector3(local.convDir.z, 0, -local.convDir.x).multiplyScalar(0.8)).setY(0);
        hits.plant_floor_out_conveyor = box(0.6, 0.3, 0.8, 0x000000, end.x, end.y + 0.08, end.z, props); hits.plant_floor_out_conveyor.material.visible = false;
        // The andon and the presses: epi-plant's controls on the real floor, lit cylinders on the stand-in.
        if (M.setAndon) local.andonCtl = M;
        else {
          const an = wp("plant_floor_andon");
          local.andon = [0x2ecc55, 0xe0a020, 0xd03028].map(function (c, i) {
            const m = mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.16, 16), new THREE.MeshStandardMaterial({ color: c, emissive: c, emissiveIntensity: i === 0 ? 2.2 : 0.05 }), props);
            m.position.set(an.x, an.y + i * 0.17, an.z); return m;
          });
        }
        // Linda and Dale stand in as capsules until the floor has people at their marks.
        local.linda = meshUnder(node("plant_floor_linda")) ? node("plant_floor_linda") : person(props, 0x5a2a3a, 1.68);
        if (local.linda.parent === props) local.linda.position.copy(wp("plant_floor_linda"));
        local.dale = person(props, 0x243a5a, 1.82); local.dale.position.copy(wp("plant_floor_dale_start"));
        // The player's chair across the desk from Linda: epi-plant's marker (foot level, userData.seatY), or one of ours.
        const desk = wp("plant_floor_office_desk"), linda = wp("plant_floor_linda");
        const mark = node("plant_floor_office_chair_player");
        let chairAt;
        if (mark) chairAt = wp("plant_floor_office_chair_player");
        else {
          chairAt = new THREE.Vector3(desk.x, 0, desk.z + (desk.z - linda.z) * 0.95);
          box(0.5, 0.06, 0.5, 0x2a2a2e, chairAt.x, 0.46, chairAt.z, props); box(0.5, 0.5, 0.06, 0x2a2a2e, chairAt.x, 0.72, chairAt.z + 0.25, props);
        }
        const seatY = mark && isFinite(mark.userData.seatY) ? mark.userData.seatY : 0.46;
        local.chairSeat = new THREE.Object3D(); props.add(local.chairSeat);
        local.chairSeat.position.set(chairAt.x, chairAt.y + seatY + 0.72, chairAt.z);
        // Looking at Linda: lookAt points an Object3D's +z at the target, so aim it at the point opposite her.
        local.chairSeat.lookAt(new THREE.Vector3(2 * chairAt.x - linda.x, local.chairSeat.position.y, 2 * chairAt.z - linda.z));
        const back = chairAt.clone().sub(linda).setY(0).normalize();
        local.chairStand = new THREE.Object3D(); props.add(local.chairStand);
        local.chairStand.position.set(chairAt.x + back.x * 0.6 + back.z * 0.4, 0, chairAt.z + back.z * 0.6 - back.x * 0.4);
        // Standing up, he faces the office door (the way out).
        const door = wp("plant_floor_office_door");
        local.chairStand.lookAt(new THREE.Vector3(2 * local.chairStand.position.x - door.x, 0, 2 * local.chairStand.position.z - door.z));
        // The envelope: epi-plant's separate mesh (moved into our props so it can be picked up), or one of ours.
        const envNode = node("plant_floor_envelope");
        if (real && meshUnder(envNode)) { props.attach(envNode); local.envelope = envNode; }
        else { const ev = wp("plant_floor_envelope"); local.envelope = box(0.24, 0.006, 0.11, 0xd9c79c, ev.x, ev.y, ev.z, props); }
        const bd = wp("plant_floor_badge_drop");
        local.badgeDesk = box(0.054, 0.004, 0.086, 0xe8e8ea, bd.x, bd.y, bd.z, props); local.badgeDesk.visible = false;
        hits.plant_floor_envelope = hitAt(props, "plant_floor_envelope", 0.3, 0.1, 0.2);
        hits.plant_floor_badge_drop = hitAt(props, "plant_floor_badge_drop", 0.4, 0.1, 0.3);
        if (!real) [[-6, -3], [6, -3], [0, 4], [9, -5]].forEach(function (p) { const l = new THREE.PointLight(0xf0f2ff, 22, 16, 2); l.position.set(conv.x + p[0], 5.0, conv.z + p[1]); props.add(l); });
        // 5:47 is before dawn; after the clock jump to 9:15 the clerestories show an overcast day.
        if (M.setDaylight) M.setDaylight(phase === "press" ? 0 : 1);
      }
    };
    function person(parent, shirt, h) {
      const g = new THREE.Group(); parent.add(g);
      mesh(new THREE.CapsuleGeometry(0.2, h - 0.75, 6, 12), mat({ color: shirt, roughness: 0.8 }), g).position.y = (h - 0.3) / 2;
      mesh(new THREE.SphereGeometry(0.115, 16, 12), mat({ color: 0xc89a7a, roughness: 0.7 }), g).position.y = h - 0.13;
      return g;
    }
    let clockText = "05:41";
    const clockTex = K.canvasTex(256, 96, function () {});
    function drawClock() {
      const g = clockTex.image.getContext("2d");
      g.fillStyle = "#0b1410"; g.fillRect(0, 0, 256, 96); g.fillStyle = "#7dff9a"; g.font = "bold 44px monospace"; g.textAlign = "center"; g.textBaseline = "middle";
      g.fillText(clockText, 128, 50); clockTex.needsUpdate = true;
    }
    // Drawn at twice its size so it stays sharp in the close-up (PR20).
    const flyerTex = K.canvasTex(512, 680, function (g) {
      const w = 256, h = 340; g.scale(2, 2);
      g.fillStyle = "#f4f1e6"; g.fillRect(0, 0, w, h); g.fillStyle = "#222"; g.textAlign = "center";
      g.font = "bold 28px sans-serif"; g.fillText("ALL-HANDS", w / 2, 60); g.fillText("MEETING", w / 2, 94);
      g.font = "20px sans-serif"; g.fillText("Friday, 2:00 PM", w / 2, 150); g.fillText("Break room", w / 2, 180);
      g.font = "16px sans-serif"; g.fillText("Attendance required", w / 2, 250); g.fillText("Management", w / 2, 300);
    });
    const bracketGeo = (function () { const s = new THREE.Shape(); s.moveTo(0, 0); s.lineTo(0.22, 0); s.lineTo(0.22, 0.03); s.lineTo(0.03, 0.03); s.lineTo(0.03, 0.14); s.lineTo(0, 0.14); s.closePath(); return new THREE.ExtrudeGeometry(s, { depth: 0.09, bevelEnabled: false }); })();
    const bracketMat = mat({ color: 0x9aa0a6, metalness: 0.85, roughness: 0.35 });

    // ---------- Sequencing ----------
    let gen = 0; // bumped on every phase change and on end, so stale callbacks do nothing
    let phase = null;
    function later(sec, fn) { const g = gen; after(sec, function () { if (g === gen) fn(); }); }
    function afterLoadingScreen(fn) {
      const boot = window.EPI_BOOT;
      if (!boot || !boot.isShown()) fn(); else later(0.2, function () { afterLoadingScreen(fn); });
    }
    // Plays one line and calls done when it ends: "epiphany:voice-ended" for lines, "epiphany:thought-ended" for thoughts.
    function play(id, done) {
      const line = STORY.LINES[id], g = gen, thought = line.kind === "p";
      const ev = thought ? "epiphany:thought-ended" : "epiphany:voice-ended";
      function fin(e) {
        if (thought && e && e.detail && e.detail.key !== id) return;
        window.removeEventListener(ev, fin);
        if (done && g === gen) done();
      }
      window.addEventListener(ev, fin);
      // A thought waits its turn behind any line or thought until it plays; only a phase change drops it.
      (function tryPlay() {
        if (g !== gen) { window.removeEventListener(ev, fin); return; }
        const ok = K.line(id);
        if (thought && ok === false) after(0.3, tryPlay);
      })();
    }
    // Runs a list of line ids, pauses (numbers, seconds) and calls (functions) in order.
    function chain(list, done) {
      let i = 0;
      (function next() {
        if (i >= list.length) { if (done) done(); return; }
        const it = list[i++];
        if (typeof it === "number") later(it, next);
        else if (typeof it === "function") { it(); next(); }
        else play(it, next);
      })();
    }
    function advance(id) {
      const r = SIM.prologueAdvance(ctx.getState(), id);
      if (!r.ok) return false;
      ctx.setState(r.state);
      gen++;
      if (r.handedOff) finish(); else enterPhase(r.state.prologue.phase, false);
      return true;
    }
    // Fades out, runs then(done), and fades back in once done is called (after a space has loaded).
    function cut(then) { fadeOut(function () { then(function () { later(0.3, fadeIn); }); }); }
    function sitLot(instant) {
      FP().sitIn(local.lotSeat, node("plant_lot_player_stand"), { instant: !!instant });
    }

    // resume: the phase was loaded from a save (or the prologue just started), so the player starts at its space.
    function enterPhase(id, resume) {
      phase = id;
      dropShot();
      if (id === "lot") {
        // The opening line waits for the lot to mount and the loading screen to lift, then a 1 s beat.
        enterSpace("plant_lot", function () {
          sitLot(true);
          afterLoadingScreen(function () { later(1.0, function () { chain(["n_pro_open", 0.5, "p_pro_early"]); }); });
        });
      } else if (id === "clock_in") {
        clockText = hhmm(ctx.getState().clockMin);
        const go = function (done) { enterSpace("plant_entrance", done); };
        if (resume) go(); else cut(go);
      } else if (id === "press") {
        local.moved = 0; local.running = true;
        const go = function (done) { enterSpace("plant_floor", function () { atStation(); if (done) done(); }); if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_floor"); };
        if (resume) go(); else cut(go);
      } else if (id === "follow") {
        // A resumed save mounts the floor first (asynchronously for the real one); the scene runs once it is there.
        const stop = function () {
          if (space && space.mount.setDaylight) space.mount.setDaylight(1);
          local.running = false; local.winding = 0;
          tween(3, function (k) { local.winding = k; });
          if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_stopped");
          later(2, function () { play("p_pro_stopped"); });
          later(3.5, daleComesOver);
        };
        if (resume) enterSpace("plant_floor", function () { atStation(); stop(); }); else stop();
      } else if (id === "take_envelope") {
        const sit = function () {
          FP().sitIn(local.chairSeat, local.chairStand, { instant: !!resume, exitKeys: false });
          later(1.2, function () {
            chain(["v_pro_linda_seat", 0.4, "v_pro_linda_cut", 0.4, "v_pro_dale_work", 0.4, "p_pro_eleven", 0.4, "v_pro_linda_envelope"], function () { local.envelopeReady = true; });
          });
        };
        if (resume) enterSpace("plant_floor", function () { placeDaleInOffice(); sit(); }); else sit();
      } else if (id === "return_badge") {
        const ask = function () { play("v_pro_linda_badge", function () { local.badgeReady = true; }); };
        if (resume) enterSpace("plant_floor", function () { placeDaleInOffice(); FP().sitIn(local.chairSeat, local.chairStand, { instant: true, exitKeys: false }); local.envelope.visible = false; ask(); });
        else ask();
      } else if (id === "walk_out") {
        // Off the floor: the state's walk out is three scenes (walk_out, clear_locker, to_car), one per space.
        if (resume) { enterSpace("plant_floor", function () { local.standing = true; const d = wp("plant_floor_office_door"); FP().setPose({ x: d.x - 0.6, z: d.z, yaw: Math.PI / 2, pitch: 0 }); }); return; }
        chain(["v_pro_dale_sorry", 0.6], function () { FP().exitFocus(); local.standing = true; later(1.2, function () { play("p_pro_dont_look"); }); });
      } else if (id === "clear_locker") {
        local.bagged = false; local.saidBadge = false;
        enterSpace("plant_entrance", function () {
          const d = wp("plant_entrance_door_floor"), sp = space.mount.spawn, lk = wp("plant_entrance_locker");
          const at = { x: d.x + (sp.x - d.x) * 0.25, z: d.z + (sp.z - d.z) * 0.25 }; // just inside the door from the floor
          FP().setPose({ x: at.x, z: at.z, yaw: yawTo(at, lk), pitch: 0 });
        });
      } else if (id === "to_car") {
        enterSpace("plant_lot", function () {
          const d = wp("plant_lot_entrance_door"), car = wp("plant_lot_car_door");
          const at = d.clone().addScaledVector(car.clone().sub(d).setY(0).normalize(), 1.6);
          FP().setPose({ x: at.x, z: at.z, yaw: yawTo(at, car), pitch: 0 });
          later(0.8, function () { play("p_pro_okay"); });
        });
      } else if (id === "drive") {
        runDrive(resume);
      }
    }
    function hhmm(min) { const m = Math.round(min) % 1440; return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0"); }
    function walkPerson(p, path, speed, done) {
      const pts = path.map(function (q) { return q.clone(); });
      let i = 0;
      (function leg() {
        if (i >= pts.length) { if (done) done(); return; }
        const from = p.position.clone(), to = pts[i++], dist = from.distanceTo(to), sec = Math.max(0.2, dist / speed);
        p.rotation.y = Math.atan2(to.x - from.x, to.z - from.z);
        tween(sec, function (k) { p.position.lerpVectors(from, to, k); p.position.y = Math.abs(Math.sin(k * sec * 6)) * 0.03; }, leg);
      })();
    }
    // The player's place on the line: at the station, facing the out-conveyor's end, eyes on the belt.
    function atStation() {
      const st = wp("plant_floor_station"), end = wp("plant_floor_out_conveyor");
      FP().setPose({ x: st.x, z: st.z, yaw: yawTo(st, end), pitch: -0.3 });
    }
    function daleComesOver() {
      const pose = FP().getPose(), me = new THREE.Vector3(pose.x, 0, pose.z);
      const start = local.dale.position.clone(), dir = start.clone().sub(me).setY(0).normalize();
      const stop = me.clone().addScaledVector(dir, 2.0);
      // epi-plant's floor marks where the supervisor stops; on the stand-in he comes around the line's end.
      const conv = wp("plant_floor_out_conveyor");
      const path = node("plant_floor_supervisor_stop") ? [wp("plant_floor_supervisor_stop").setY(0)] : [new THREE.Vector3(conv.x - 3, 0, me.z), stop];
      walkPerson(local.dale, path, 1.3, function () {
        chain(["v_pro_dale_office", 0.3, "p_pro_minute"], function () {
          local.followReady = true;
          const door = wp("plant_floor_office_door");
          walkPerson(local.dale, [new THREE.Vector3(door.x - 1.5, 0, door.z), new THREE.Vector3(door.x, 0, door.z), officeDaleSpot()], 1.2);
        });
      });
    }
    function officeDaleSpot() { const l = wp("plant_floor_linda"), d = wp("plant_floor_office_desk"); return new THREE.Vector3(d.x + 0.9, 0, l.z + 0.3); }
    function placeDaleInOffice() { local.dale.position.copy(officeDaleSpot()); }

    // ---------- What E does ----------
    const anchorItems = {};
    // reach (meters) overrides the controller's use reach for a thing the player cannot get close to.
    function item(anchor, label, when, action, reach) {
      const def = K.addItem({ id: "pro_" + anchor, label: label, mesh: new THREE.Object3D(), station: "any", reach: reach, when: function () { return K.isPrologue() && !!hits[anchor] && space && when(); }, action: action });
      Object.defineProperty(def, "mesh", { get: function () { return hits[anchor] || dummy; } });
      anchorItems[anchor] = def;
    }
    const dummy = new THREE.Object3D();
    item("plant_lot_entrance_door", "Door", function () { return phase === "lot" && !FP().isFocused(); }, function () { advance("lot"); }, 2.0);
    item("plant_lot_car_door", "Car", function () { return phase === "to_car" && !FP().isFocused(); }, function () {
      sitLot(false);
      later(1.2, function () { fadeOut(function () { advance("to_car"); }); });
    });
    item("plant_entrance_time_clock", "Time clock", function () { return phase === "clock_in"; }, function () {
      clockText = "IN " + hhmm(ctx.getState().clockMin); drawClock(); K.blip(1800, 1800, 0.08, 0.05, "square");
      later(0.8, function () { advance("clock_in"); });
    });
    item("plant_entrance_locker", "Locker", function () { return phase === "clock_in" || (phase === "clear_locker" && !local.bagged); }, function () {
      const pv = local.lockerPivot;
      const h = local.lockerHome, o = local.lockerOpen;
      tween(0.5, function (k) { pv.rotation.y = h + o * ease(k); }, function () {
        if (phase === "clear_locker" && !local.bagged) {
          local.bagged = true; play("p_pro_money");
          ["plant_entrance_locker_thermos", "plant_entrance_locker_photo"].forEach(function (n) { const x = node(n); if (x) x.visible = false; });
        }
        later(1.4, function () { tween(0.5, function (k) { pv.rotation.y = h + o * (1 - ease(k)); }); });
      });
    }, 2.0); // the locker bank stops the player about 1.5 m from the door
    item("plant_floor_out_conveyor", "Bracket", function () { return phase === "press" && !local.carrying && local.moved < PRESS_N; }, function () {
      local.carrying = true;
      const b = local.conveyor[local.conveyor.length - 1], t = local.tubPos;
      const from = b.position.clone(), to = new THREE.Vector3(t.x - 0.2 + (local.moved % 3) * 0.18, 0.12 + Math.floor(local.moved / 3) * 0.05, t.z - 0.1 + (local.moved % 2) * 0.2);
      tween(0.7, function (k) { const e = ease(k); b.position.lerpVectors(from, to, e); b.position.y += Math.sin(k * Math.PI) * 0.35; b.rotation.z = e * 1.4; }, function () {
        local.conveyor.pop();
        const nb = mesh(bracketGeo.clone(), bracketMat, space.props); nb.position.copy(local.conveyor[0].position).addScaledVector(local.convDir, -0.4); local.conveyor.unshift(nb);
        local.moved++; local.carrying = false; K.burst(0.05, 0.12, "bandpass", 2400, 4);
        if (local.moved === 4) play("p_pro_rhythm");
        if (local.moved === PRESS_N) { local.running = false; fadeOut(function () { advance("press"); later(1.0, fadeIn); }); }
      });
    });
    item("plant_floor_envelope", "Envelope", function () { return phase === "take_envelope" && local.envelopeReady; }, function () {
      local.envelopeReady = false;
      const env = local.envelope, from = env.position.clone(), to = wp("plant_floor_envelope").add(new THREE.Vector3(0, 0.25, 0.45));
      tween(0.6, function (k) { env.position.lerpVectors(from, to, ease(k)); env.rotation.x = -0.6 * ease(k); }, function () { env.visible = false; later(0.3, function () { advance("take_envelope"); }); });
    });
    item("plant_floor_badge_drop", "Badge", function () { return phase === "return_badge" && local.badgeReady; }, function () {
      local.badgeReady = false; local.badgeDesk.visible = true;
      K.burst(0.03, 0.1, "bandpass", 1500, 2);
      later(0.6, function () { advance("return_badge"); });
    });

    // ---------- Zones and looks, checked every frame ----------
    const camDir = new THREE.Vector3();
    function near(name, r) { const o = node(name); if (!o) return false; const p = FP().getPose(), v = wp(name); return Math.hypot(p.x - v.x, p.z - v.z) < (r || o.userData.radius || 1); }
    function looksAt(obj, maxDist, maxAngle) {
      const p = new THREE.Vector3(); obj.getWorldPosition(p);
      const eye = K.camera.position; const d = p.clone().sub(eye); const dist = d.length();
      K.camera.getWorldDirection(camDir);
      return dist < maxDist && d.normalize().dot(camDir) > Math.cos(maxAngle);
    }
    function tickZones() {
      if (!space || !FP()) return;
      // The entrance's spawn faces the flyer: the close-up waits until the player has had 2 s in the scene with the
      // loading screen down (space.at restarts while it is up).
      if (window.EPI_BOOT && window.EPI_BOOT.isShown()) space.at = runT;
      if (phase === "clock_in" && space.id === "plant_entrance" && !local.saidFlyer && runT - space.at > 2 && looksAt(local.flyer, 2.5, 0.45)) {
        local.saidFlyer = true;
        // The close-up (PR20) holds through both lines, then hands the view back.
        startShot(local.flyer);
        later(0.5, function () { play("p_pro_flyer", function () { later(0.6, function () { play("p_pro_nothing", function () { later(0.5, endShot); }); }); }); });
      }
      if (phase === "follow" && local.followReady && near("plant_floor_office_door")) { local.followReady = false; advance("follow"); }
      if (phase === "walk_out" && space && space.id === "plant_floor") {
        if (local.standing && near("plant_floor_door_entrance")) { local.standing = false; advance("walk_out"); }
      }
      if (phase === "clear_locker" && space && space.id === "plant_entrance") {
        if (!local.saidBadge && local.bagged && near("plant_entrance_time_clock", 2.0)) { local.saidBadge = true; play("p_pro_badge"); }
        if (local.bagged && near("plant_entrance_door_lot")) { local.bagged = false; advance("clear_locker"); }
      }
    }

    // ---------- The flyer close-up (PR20) ----------
    // Tim: "When he says 'That's new' it isn't clear what he's talking about. Have the camera zoom in and focus on
    // that." From the player's view the camera turns to the flyer and narrows to frame it, and the focus racks onto it
    // (soft at first, sharp as the zoom settles; the background stays soft). It holds through "That's new." and
    // "Probably nothing.", then eases back to the player's view. Look input is swallowed and walking stops (game.html
    // does not run the controller while this owns the camera) only during the shot; the HUD cues hide with it.
    const SHOT_IN = 0.8, SHOT_OUT = 0.8, SHOT_MAX = 14, FLYER_FRAME_M = 0.46; // the flyer (0.28 m) fills ~60% of the height
    let shot = null;
    const shotFrom = new THREE.Quaternion(), shotTo = new THREE.Quaternion(), shotEye = new THREE.Vector3(), shotAt = new THREE.Vector3();
    const shotM = new THREE.Matrix4(), shotE = new THREE.Euler(0, 0, 0, "YXZ"), UP = new THREE.Vector3(0, 1, 0);
    function hudCinematic(on) {
      const h = window.__EPIPHANY__ && window.__EPIPHANY__.hud;
      if (h && h.setCinematic) h.setCinematic(on);
      document.body.classList.toggle("epiProShot", on);
    }
    function startShot(obj) {
      shot = { obj: obj, k: 0, dir: 1, t: 0, fov0: null, dist: 2 };
      FP().setLookConsumer(function () { return true; });
      hudCinematic(true);
    }
    function endShot() { if (shot) shot.dir = -1; }
    // Ends the shot at once (a phase change or the runtime ending under it).
    function dropShot() {
      if (!shot) return;
      if (shot.fov0 !== null) { K.camera.fov = shot.fov0; K.camera.updateProjectionMatrix(); }
      if (FP()) FP().setLookConsumer(null);
      hudCinematic(false);
      shot = null;
    }
    function cameraOverride(cam, dt) {
      if (!shot || !FP()) return false;
      const s = shot;
      if (s.fov0 === null) s.fov0 = cam.fov;
      s.t += dt;
      if (s.t > SHOT_MAX) s.dir = -1; // a line that never ends does not keep the camera
      s.k = Math.max(0, Math.min(1, s.k + s.dir * dt / (s.dir > 0 ? SHOT_IN : SHOT_OUT)));
      // From (and back to) the player's own view; the player cannot move during the shot.
      const p = FP().getPose();
      shotEye.set(p.eyeX, p.eyeY, p.eyeZ);
      shotFrom.setFromEuler(shotE.set(p.pitch, p.yaw, 0, "YXZ"));
      s.obj.getWorldPosition(shotAt);
      shotTo.setFromRotationMatrix(shotM.lookAt(shotEye, shotAt, UP));
      s.dist = shotEye.distanceTo(shotAt);
      const e = ease(s.k);
      const fovTo = Math.max(6, Math.min(s.fov0, 2 * Math.atan(FLYER_FRAME_M / 2 / s.dist) * 180 / Math.PI));
      cam.position.copy(shotEye);
      cam.quaternion.slerpQuaternions(shotFrom, shotTo, e);
      cam.fov = s.fov0 + (fovTo - s.fov0) * e;
      cam.updateProjectionMatrix();
      if (s.dir < 0 && s.k <= 0) { dropShot(); return false; }
      return true;
    }
    // The focus racks from well behind the flyer onto it as the zoom settles (the last 60% of the move in).
    function focusDistance() {
      if (!shot) return 2;
      const r = ease(Math.max(0, Math.min(1, (shot.k - 0.4) / 0.6)));
      return shot.dist * (3 - 2 * r);
    }

    // ---------- The drive home, about 24 s, in the real car ----------
    // The morning lot brings the road. The player's car leaves its stall for the eastbound lane, 224 m short of the
    // stop line: 14 s at 14 m/s, then 4 s of braking to stop at the line as the signal turns red. The temperature
    // needle climbs from 8 s and the steam pours from 17 s.
    let drive = null, steam = null;
    const GAUGES = { tach: 270, speed: 270, fuel: 120, temp: 120 }; // sweep degrees (garage_car.json)
    function runDrive(resume) {
      drive = { t: 0, v: CRUISE, s: 0, temp: 0.5, ready: false };
      enterSpace("plant_lot", function () {
        const seat = node("car_seat_eye_fl"), stand = node("car_stand_fl");
        let car = seat; while (car && car.parent && car.parent !== space.mount.root) car = car.parent;
        const path = [];
        for (let i = 0; node("plant_road_path_" + i); i++) path.push(wp("plant_road_path_" + i));
        if (!seat || !stand || !car || path.length < 2) { console.error("[prologue] the drive needs the car seat and the road path"); later(1, function () { advance("drive"); }); return; }
        const end = path[path.length - 1], dir = end.clone().sub(path[0]).setY(0).normalize();
        const dist = CRUISE * CRUISE_SEC + CRUISE * BRAKE_SEC / 2;
        drive.car = car; drive.from = end.clone().addScaledVector(dir, -dist); drive.dir = dir; drive.baseY = car.position.y;
        // The car's nose is its -z: turn it down the road, parented in the plant's (unrotated) frame.
        car.rotation.set(0, Math.atan2(-dir.x, -dir.z), 0);
        placeCar(0);
        drive.needles = {};
        Object.keys(GAUGES).forEach(function (k) { drive.needles[k] = node("car_gauge_" + k + "_needle"); });
        car.traverse(function (o) { if (o.isMesh) (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) { if (/gw_int_gauge_(print|needle)/.test(m.name || "") && m.emissive) m.emissiveIntensity = 1; }); });
        // sitIn needs open floor at the standing spot: a strip along the road stands in for the lot's walk map.
        const sp = wp("car_stand_fl"), RC = window.EPIPHANY_FP.roomCollision;
        FP().setSpace({ collision: RC(Math.min(sp.x, end.x) - 4, sp.z - 4, Math.max(sp.x, end.x) + 4, sp.z + 4), spawn: { x: sp.x, z: sp.z, yaw: 0, pitch: 0 } });
        // car_seat_eye_fl sits low and close to the A-pillar: the dash hides the hood and the pillar fills the left
        // third. Until epi-garage moves the node, the eye rides 5 cm up, right and back of it, tipped 5 degrees down.
        const visors = node("car_sun_visors"); if (visors) visors.visible = false; // modeled folded down; they hide the road
        const eye = new THREE.Object3D(); eye.position.set(0.05, 0.05, 0.05); eye.rotation.x = -0.087; seat.add(eye);
        if (!FP().sitIn(eye, stand, { instant: true, exitKeys: false, follow: true })) console.error("[prologue] could not seat the player for the drive");
        const emitter = node("car_steam_emitter");
        if (emitter && window.EPIPHANY_CAR_STEAM) {
          steam = window.EPIPHANY_CAR_STEAM.createCarSteam(THREE, { emitter: emitter });
          steam.setIntensity(0); K.scene.add(steam.object);
        }
        if (space.mount.setSignal) space.mount.setSignal("green");
        drive.ready = true;
        later(0.3, fadeIn);
        later(12, function () { play("p_pro_gauge"); });
        later(20, function () { play("p_pro_kidding"); });
        later(23.5, function () { fadeOut(function () { advance("drive"); }); });
      }, { timeOfDay: "morning" });
    }
    function placeCar(s) {
      const d = drive, p = d.from.clone().addScaledVector(d.dir, s);
      d.car.parent.worldToLocal(p);
      d.car.position.set(p.x, d.baseY + (d.v > 0 ? Math.sin(d.t * 17) * 0.004 * (d.v / CRUISE) : Math.sin(d.t * 31) * 0.0015), p.z);
    }
    function needle(k, t) { const n = drive.needles[k]; if (n) n.rotation.z = -THREE.MathUtils.degToRad(GAUGES[k]) * t; }
    function tickDrive(dt) {
      const d = drive; if (!d.ready) return;
      d.t += dt;
      d.v = d.t < CRUISE_SEC ? CRUISE : Math.max(0, CRUISE * (1 - (d.t - CRUISE_SEC) / BRAKE_SEC));
      d.s += d.v * dt;
      placeCar(d.s);
      if (space.mount.setSignal) {
        const sig = d.t < 12 ? "green" : d.t < 14.5 ? "yellow" : "red";
        if (sig !== d.signal) { d.signal = sig; space.mount.setSignal(sig); }
      }
      if (d.t > 8) d.temp = Math.min(0.97, 0.5 + (d.t - 8) * 0.05);
      needle("temp", d.temp);
      needle("speed", d.v * 2.237 / 120); // mph on a 120 mph dial
      needle("tach", (d.v > 0 ? 0.12 + 0.18 * d.v / CRUISE : 0.1) + Math.sin(d.t * 23) * 0.004);
      needle("fuel", 0.22);
      if (steam) { steam.setIntensity(Math.max(0, Math.min(1, (d.t - 17) / 3))); steam.update(dt, ctx.camera); }
    }

    // Look-at thoughts here (STORY.LOOK_AT for the lot and the entrance), once per save: the crosshair rests on the
    // thing within reach, no line is playing, and 15 s have passed since the last one (the scenes are short).
    let lookId = null, lookDwell = 0;
    function tickLook(dt) {
      if (!space) return;
      const heard = (ctx.getState().prologue && ctx.getState().prologue.heard) || {};
      let hit = null;
      Object.keys(STORY.LOOK_AT).forEach(function (id) {
        const def = STORY.LOOK_AT[id];
        if (hit || heard[id] || def.space !== space.id || !!def.seated !== !!FP().isFocused()) return;
        for (let i = 0; i < def.nodes.length; i++) { const o = node(def.nodes[i]); if (o && looksAt(o, STORY.LOOK_DIST_M + (def.seated ? 30 : 0), 0.18)) { hit = id; return; } }
      });
      if (hit !== lookId) { lookId = hit; lookDwell = 0; }
      if (!lookId) return;
      lookDwell += dt;
      const busy = ctx.audio && ctx.audio.isVoicePlaying && ctx.audio.isVoicePlaying();
      if (lookDwell < STORY.LOOK_DWELL_SEC || busy || runT - lastLineAt < 15) return;
      if (K.line(lookId) === false) return;
      const st = ctx.getState(), pr = Object.assign({}, st.prologue, { heard: Object.assign({}, st.prologue.heard || {}) });
      pr.heard[lookId] = true;
      ctx.setState(Object.assign({}, st, { prologue: pr }));
      lookId = null;
    }

    K.onTick(function (dt, elapsed) {
      if (!K.isPrologue()) return;
      tickLook(dt);
      tickZones();
      if (space && space.id === "plant_floor" && local.conveyor) {
        const speed = local.running ? 1 : Math.max(0, 1 - (local.winding || 0));
        const andon = phase === "press" ? "green" : speed < 0.05 ? "red" : "yellow";
        if (local.andonCtl) {
          if (andon !== local.andonState) { local.andonState = andon; local.andonCtl.setAndon(andon); }
          const running = phase === "press" && speed > 0.05;
          if (running !== local.lineState && local.andonCtl.setLineRunning) { local.lineState = running; local.andonCtl.setLineRunning(running); }
        } else if (local.andon) {
          local.andon[0].material.emissiveIntensity = andon === "green" ? 2.2 : 0.05;
          local.andon[1].material.emissiveIntensity = andon === "red" ? 1.6 + Math.sin(elapsed * 6) * 0.6 : 0.05;
        }
        if (phase === "press" && local.running && !local.carrying) {
          const lead = local.conveyor[local.conveyor.length - 1];
          if (lead.position.clone().sub(local.convEnd).dot(local.convDir) < -0.1) local.conveyor.forEach(function (b) { b.position.addScaledVector(local.convDir, dt * 0.18 * speed); });
        }
      }
      if (drive && phase === "drive" && space) tickDrive(dt);
    });

    // The drive home is over and the sim has opened the discovery on Saturday morning: back to the garage.
    function finish() {
      if (ctx.audio && ctx.audio.clearVoiceQueue) ctx.audio.clearVoiceQueue(true);
      FP().exitFocus();
      FP().setSpace(null);
      dispose();
      if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_garage_morning");
      if (ctx.onHandOff) ctx.onHandOff();
      fadeIn();
    }
    function dispose() {
      if (!alive) return;
      dropShot();
      alive = false; gen++; phase = null; drive = null;
      leaveSpace();
      syncItems();
      if (steam) { steam.dispose(); steam = null; }
      owned.forEach(function (x) { if (x && x.dispose) x.dispose(); });
      if (fade.parentNode) fade.parentNode.removeChild(fade);
      if (window.__EPIPHANY__ && window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view === view) delete window.__EPIPHANY__.prologue;
    }
    // E targets: the game's interactables list gets the items whose gates are open this frame.
    function syncItems() {
      const list = ctx.interactables;
      for (let i = list.length - 1; i >= 0; i--) if (list[i].prologue) list.splice(i, 1);
      if (!alive) return;
      items.forEach(function (it) {
        if (!it.when()) return;
        const m = it.mesh;
        list.push({ id: it.id, prologue: true, label: it.label, mesh: m, action: it.action, reach: it.reach,
          hitDistance: function (rc) { const h = rc.intersectObject(m, true)[0]; return h ? h.distance : Infinity; } });
      });
    }
    function update(dt, elapsed) {
      if (!alive) return;
      runT += dt;
      const list = tweens; tweens = [];
      for (let i = 0; i < list.length; i++) {
        const t = list[i]; t.t += dt; const k = Math.min(1, t.t / t.dur); t.fn(k);
        if (k >= 1) { if (t.done) t.done(); } else tweens.push(t);
      }
      for (let i = 0; i < tickers.length; i++) tickers[i](dt, elapsed);
      syncItems();
    }
    // Start at the saved phase's beginning (a new game starts at "lot").
    enterPhase(ctx.getState().prologue.phase, true);
    later(0.2, fadeIn);

    // Test hooks for the scripted runs (epi-logic's end-to-end run and tools/proofs/act1_story/prologue_run.mjs).
    const view = function () {
      const pose = FP() ? FP().getPose() : null;
      return { phase: phase, space: phase === "drive" ? "car" : space ? space.id : null, waitingFor: waitingFor(), voiceLog: voiceLog.slice(), t: Math.round(runT * 10) / 10, tweens: tweens.length, carrying: !!local.carrying, seated: !!(FP() && FP().isFocused()), moved: local.moved,
        ready: { follow: !!local.followReady, envelope: !!local.envelopeReady, badge: !!local.badgeReady, bagged: !!local.bagged },
        pose: pose ? { x: Math.round(pose.x * 100) / 100, z: Math.round(pose.z * 100) / 100 } : null, drive: drive ? Math.round(drive.t * 10) / 10 : null, shot: shot ? { k: Math.round(shot.k * 100) / 100, dir: shot.dir, fov: Math.round(K.camera.fov * 10) / 10 } : null };
    };
    // The anchor or zone the current step waits on, so a scripted run can say where it got stuck.
    function waitingFor() {
      switch (phase) {
        case "lot": return FP() && FP().isFocused() ? "stand up" : "plant_lot_entrance_door";
        case "clock_in": return "plant_entrance_time_clock";
        case "press": return "plant_floor_out_conveyor";
        case "follow": return local.followReady ? "plant_floor_office_door" : "Dale's line";
        case "take_envelope": return local.envelopeReady ? "plant_floor_envelope" : "the office lines";
        case "return_badge": return local.badgeReady ? "plant_floor_badge_drop" : "Linda's line";
        case "walk_out": return local.standing ? "plant_floor_door_entrance" : "Dale's line";
        case "clear_locker": return local.bagged ? "plant_entrance_door_lot" : "plant_entrance_locker";
        case "to_car": return "plant_lot_car_door";
        case "drive": return "the drive";
        default: return null;
      }
    }
    window.__EPIPHANY__ = window.__EPIPHANY__ || {};
    window.__EPIPHANY__.prologue = {
      view: view,
      // Moves the state forward to a later phase (as a save made there would load) and enters it as a resume.
      jumpTo: function (id) {
        let st = ctx.getState();
        while (st.prologue.phase !== id) {
          const r = SIM.prologueAdvance(st, st.prologue.phase);
          if (!r.ok || r.handedOff) return "no_phase";
          st = r.state;
        }
        if (ctx.audio && ctx.audio.clearVoiceQueue) ctx.audio.clearVoiceQueue(true);
        if (FP().isFocused()) FP().exitFocus();
        ctx.setState(st); gen++;
        Object.keys(local).forEach(function (k) { delete local[k]; });
        enterPhase(id, true);
        return "ok";
      },
      // World position and effective visibility of named nodes in the current space, for proofs.
      inspect: function (names) {
        const out = {};
        names.forEach(function (n) {
          const o = node(n); if (!o) { out[n] = null; return; }
          let vis = true; for (let x = o; x; x = x.parent) if (!x.visible) vis = false;
          const v = wp(n); out[n] = { vis: vis, p: [v.x, v.y, v.z].map(function (q) { return Math.round(q * 1000) / 1000; }) };
        });
        const c = ctx.camera; out.camera = { p: [c.position.x, c.position.y, c.position.z].map(function (q) { return Math.round(q * 1000) / 1000; }), fov: c.fov, near: c.near };
        return out;
      },
      // Runs what E runs on that anchor, through the same gates: "ok", "not_available" or "no_item".
      interact: function (anchor) { const it = anchorItems[anchor]; if (!it) return "no_item"; if (!it.when()) return "not_available"; it.action(); return "ok"; },
      // Stands the player in a zone (or at any node, offset by dx, dz), facing along their current yaw.
      enterZone: function (name, dx, dz) { if (!node(name)) return "no_node"; const v = wp(name), p = FP().getPose(); return FP().setPose({ x: v.x + (dx || 0), z: v.z + (dz || 0), yaw: p.yaw, pitch: p.pitch }) ? "ok" : "blocked"; },
      standUp: function () { FP().exitFocus(); return "ok"; },
      // Puts the player at the nearest open spot within 1.6 m of a node, facing it, as a player walking up would.
      approach: function (name) {
        if (!node(name)) return "no_node";
        const v = wp(name);
        for (let r = 0.35; r <= 1.6; r += 0.1) for (let i = 0; i < 24; i++) {
          const a = i / 24 * Math.PI * 2, x = v.x + Math.cos(a) * r, z = v.z + Math.sin(a) * r;
          if (FP().setPose({ x: x, z: z, yaw: Math.atan2(-(v.x - x), -(v.z - z)), pitch: 0 })) {
            const p = FP().getPose();
            FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(v.x - p.eyeX), -(v.z - p.eyeZ)), pitch: Math.atan2(v.y - p.eyeY, Math.hypot(v.x - p.eyeX, v.z - p.eyeZ)) });
            return "ok";
          }
        }
        return "blocked";
      },
      // Turns the player toward a node, as the player's own look would.
      lookAt: function (name) { const v = wp(name), p = FP().getPose(); FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(v.x - p.eyeX), -(v.z - p.eyeZ)), pitch: Math.atan2(v.y - p.eyeY, Math.hypot(v.x - p.eyeX, v.z - p.eyeZ)) }); return "ok"; }
    };
    // Wayfinding (act1_wayfind.js): what the step wants the player to reach, the place's name, and the step's line
    // as the stall hint. A node with meshes is cued itself; an empty one gets its E target or a door-sized marker.
    const PHASE_TEXT = {};
    SIM.PROLOGUE_PHASES.forEach(function (ph) { PHASE_TEXT[ph.id] = ph.text; });
    function marker(name, w, h, d) {
      const o = node(name);
      if (o && meshUnder(o)) return o;
      if (hits[name]) return hits[name];
      space.marks = space.marks || {};
      if (!space.marks[name] && o) space.marks[name] = hitAt(space.props, name, w, h, d, h / 2);
      return space.marks[name] || null;
    }
    function wayTarget() {
      if (!alive || !space || !FP() || phase === "drive") return null;
      let obj = null, place = null;
      if (phase === "lot") { obj = marker("plant_lot_entrance_door", 1.0, 2.2, 0.2); place = "Plant door"; }
      else if (phase === "clock_in") { obj = marker("plant_entrance_time_clock", 0.4, 0.5, 0.4); place = "Time clock"; }
      else if (phase === "press" && local.moved < PRESS_N && local.conveyor) { obj = local.conveyor[local.conveyor.length - 1]; place = "Out-conveyor"; }
      else if (phase === "follow" && local.followReady) { obj = local.dale; place = "Dale"; }
      else if (phase === "take_envelope" && local.envelopeReady) { obj = local.envelope; place = "Linda's desk"; }
      else if (phase === "return_badge" && local.badgeReady) { obj = hits.plant_floor_badge_drop; place = "Linda's desk"; }
      else if (phase === "walk_out" && local.standing) {
        const leaves = ["plant_floor_entrance_door_l", "plant_floor_entrance_door_r"].map(node).filter(function (o) { return o && meshUnder(o); });
        obj = leaves.length ? leaves : marker("plant_floor_door_entrance", 1.4, 2.2, 0.3); place = "Exit door";
      }
      else if (phase === "clear_locker") {
        if (!local.bagged) { obj = marker("plant_entrance_locker", 0.7, 1.8, 0.7); place = "Your locker"; }
        else { obj = marker("plant_entrance_door_lot", 1.4, 2.2, 0.3); place = "Lot door"; }
      } else if (phase === "to_car") {
        // The whole car: the driver's door's ancestor just under the lot's root.
        let car = node("car_door_fl");
        while (car && car.parent && car.parent !== space.mount.root) car = car.parent;
        obj = car && car.parent === space.mount.root ? car : hits.plant_lot_car_door; place = "Your car";
      }
      // The car's rim on its painted body shell only: all 120 largest of its 347 meshes cost about 1 ms a frame.
      const rim = phase === "to_car" ? /^gw_car_paint$/ : null;
      return obj ? { key: phase + ":" + place, obj: obj, place: place, hint: PHASE_TEXT[phase], rim: rim } : null;
    }
    // True while the player is in a space the game's own gates do not know: a stand-in room.
    const ownsView = function () { return alive && !!(space && !space.plant); };
    return { update: update, dispose: dispose, view: view, ownsView: ownsView, wayTarget: wayTarget, cameraOverride: cameraOverride, focusDistance: focusDistance, inShot: function () { return !!shot; }, isAlive: function () { return alive; } };
  }

  window.EPIPHANY_PROLOGUE = { create: create };
})();
