/* Epiphany prologue, "Friday": the layoff at Halvorsen Stamping, played before the discovery (ACT1_STORY.md
 * section 14). Its own small runtime (window.EPIPHANY_PROLOGUE.create), because the garage and the discovery
 * runtime load only after it; it draws in the game's own scene and FP camera.
 * The lot and the entrance are epi-plant's (plant_3d.js, through __EPIPHANY__.plant); the press floor and the office
 * are epi-logic's stand-ins (prologue_standins.js) until epi-plant builds them. Both mount as { collision, spawn,
 * nodes, dispose } with the same node names. The player walks
 * with FP.setSpace and sits with FP.sitIn. The drive home is this file's own rig. Off unless
 * SIM.isPrologueEnabled() (localStorage epiphany_dev_prologue = "1").
 */
(function () {
  "use strict";

  // epi-plant's real lot and entrance mount through game.html's __EPIPHANY__.plant (plant_3d.js), which also calls
  // FP.setSpace. The press floor and office are epi-logic's stand-ins until epi-plant builds them.
  const REAL_SPACES = ["plant_lot", "plant_entrance"];
  const DRIVE = [120, 0, 0]; // the drive rig, far from the garage (0) and the plant spaces (200 to 400)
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
        if (r !== false) voiceLog.push(id);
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
    const paint = { color: 0x6b2a22, roughness: 0.4, metalness: 0.5 };

    // ---------- The driver's view: dash, hood, pillars, roof, wheel and the temperature gauge ----------
    const gaugeTex = K.canvasTex(128, 128, function (g) {
      g.fillStyle = "#0c0c0c"; g.beginPath(); g.arc(64, 64, 62, 0, Math.PI * 2); g.fill();
      g.strokeStyle = "#ddd"; g.lineWidth = 3; g.beginPath(); g.arc(64, 64, 48, Math.PI * 0.8, Math.PI * 2.2); g.stroke();
      g.strokeStyle = "#e0301e"; g.lineWidth = 6; g.beginPath(); g.arc(64, 64, 48, Math.PI * 1.95, Math.PI * 2.2); g.stroke();
      g.fillStyle = "#ddd"; g.font = "bold 18px sans-serif"; g.textAlign = "center"; g.fillText("C", 28, 100); g.fillText("H", 100, 100);
    });
    // The cab's origin is the driver's eye; it looks down -z.
    function buildCab(parent) {
      const c = new THREE.Group(); parent.add(c);
      box(1.7, 0.3, 0.5, 0x1e1d1c, 0.35, -0.3, -0.85, c, { roughness: 0.7 });
      box(1.8, 0.1, 1.6, paint.color, 0.35, -0.4, -1.95, c, paint); // the hood
      box(0.06, 0.62, 0.06, 0x1e1d1c, -0.47, 0.12, -1.0, c); box(0.06, 0.62, 0.06, 0x1e1d1c, 1.17, 0.12, -1.0, c);
      box(1.7, 0.08, 1.4, 0x2a2826, 0.35, 0.44, -0.25, c);
      const wh = mesh(new THREE.TorusGeometry(0.18, 0.02, 8, 28), mat({ color: 0x151515, roughness: 0.6 }), c);
      wh.position.set(0, -0.14, -0.63); wh.rotation.x = -1.15;
      const gg = mesh(new THREE.CircleGeometry(0.045, 32), new THREE.MeshBasicMaterial({ map: gaugeTex }), c);
      gg.position.set(0.13, -0.12, -0.61); gg.rotation.x = -0.55;
      const nd = mesh(new THREE.BoxGeometry(0.003, 0.036, 0.002), new THREE.MeshBasicMaterial({ color: 0xff8a3a }), gg);
      nd.geometry.translate(0, 0.016, 0.001); nd.rotation.z = 0.08 * 1.4 * Math.PI;
      const dl = new THREE.PointLight(0xffa860, 0.4, 0.8, 2); dl.position.set(0.1, -0.07, -0.55); c.add(dl);
      return { group: c, needle: nd };
    }

    // ---------- The drive rig: the cab on a road that scrolls past ----------
    const rig = new THREE.Group(); rig.name = "prologue_drive"; rig.visible = false;
    rig.position.set(DRIVE[0], DRIVE[1], DRIVE[2]); K.scene.add(rig);
    box(10, 0.02, 400, 0x232426, 0, -0.01, -150, rig);
    const dashes = [], posts = [], blocks = [];
    for (let i = 0; i < 24; i++) dashes.push(box(0.14, 0.006, 3, 0xd8d2b8, 0, 0.004, -i * 9, rig));
    for (let i = 0; i < 10; i++) {
      const p = new THREE.Group(); rig.add(p); p.position.set(i % 2 ? 6 : -6, 0, -i * 22);
      box(0.16, 6, 0.16, 0x4a4b4d, 0, 3, 0, p); box(1.2, 0.12, 0.3, 0x4a4b4d, i % 2 ? -0.6 : 0.6, 6, 0, p);
      const l = new THREE.PointLight(0xffb066, 6, 14, 2); l.position.set(i % 2 ? -0.9 : 0.9, 5.8, 0); p.add(l);
      posts.push(p);
    }
    for (let i = 0; i < 12; i++) blocks.push(box(6, 4 + (i * 37 % 5), 8, [0x4a4640, 0x3d4248, 0x55504a][i % 3], (i % 2 ? 1 : -1) * (11 + i % 3), 2.5, -i * 18, rig));
    const signal = new THREE.Group(); rig.add(signal);
    box(0.18, 5.4, 0.18, 0x3a3b3d, 4.6, 2.7, 0, signal); box(4.4, 0.16, 0.16, 0x3a3b3d, 2.4, 5.3, 0, signal);
    box(0.36, 1.0, 0.3, 0x1c1d1f, 0.6, 4.7, 0, signal);
    const red = mesh(new THREE.SphereGeometry(0.1, 16, 12), new THREE.MeshStandardMaterial({ color: 0xff2a1a, emissive: 0xff2a1a, emissiveIntensity: 3 }), signal);
    red.position.set(0.6, 5.0, 0.16);
    const redGlow = new THREE.PointLight(0xff3020, 3, 12, 2); redGlow.position.set(0.6, 5.0, 0.6); signal.add(redGlow);
    rig.add(new THREE.HemisphereLight(0x3a4560, 0x141210, 0.7));
    const driveSeat = new THREE.Object3D(); driveSeat.position.set(-0.35, 1.12, 0.25); rig.add(driveSeat);
    const driveCab = buildCab(driveSeat);
    const steamTex = K.canvasTex(64, 64, function (g) { const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, "rgba(240,240,240,0.7)"); gr.addColorStop(1, "rgba(240,240,240,0)"); g.fillStyle = gr; g.fillRect(0, 0, 64, 64); });
    const steam = [];
    for (let i = 0; i < 26; i++) { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: steamTex, transparent: true, depthWrite: false, opacity: 0 })); driveCab.group.add(s); steam.push({ s: s, t: -i * 0.18 }); }

    // ---------- Fade to black for the cuts ----------
    const fade = document.createElement("div");
    fade.style.cssText = "position:fixed;inset:0;background:#000;opacity:0;pointer-events:none;transition:opacity 0.9s;z-index:40";
    document.body.appendChild(fade);
    function fadeOut(then) { fade.style.opacity = "1"; after(1.1, then); }
    function fadeIn() { fade.style.opacity = "0"; }

    // ---------- Spaces ----------
    let space = null; // { id, mount, props }
    const local = {};
    const FALLBACK = { plant_entrance_time_clock: "plant_entrance_time_clock_display" };
    function node(name) { const n = space && space.mount.nodes; return n ? n[name] || (FALLBACK[name] && n[FALLBACK[name]]) || null : null; }
    function wp(name) { const o = node(name); const v = new THREE.Vector3(); if (o) o.getWorldPosition(v); return v; }
    function yawTo(from, to) { return Math.atan2(-(to.x - from.x), -(to.z - from.z)); }
    const PLANT = function () { return window.__EPIPHANY__ && window.__EPIPHANY__.plant; };
    function leaveSpace() {
      if (!space) return;
      if (space.real) PLANT().exit(); else space.mount.dispose();
      K.scene.remove(space.props);
      Object.keys(hits).forEach(function (k) { delete hits[k]; });
      space = null;
    }
    // Mounts a space (asynchronously for epi-plant's real ones), builds its props, then calls then().
    let loading = 0;
    function enterSpace(id, then) {
      leaveSpace();
      const ticket = ++loading, g = gen;
      const ready = function (m, real) {
        if (ticket !== loading) { if (real) PLANT().exit(); else m.dispose(); return; }
        const props = new THREE.Group(); props.name = "prologue_props_" + id; K.scene.add(props);
        space = { id: id, mount: m, props: props, real: real };
        if (!real) FP().setSpace({ collision: m.collision, spawn: m.spawn });
        try { BUILD[id](props); } catch (e) { console.error("[prologue] building " + id + ": " + (e && e.stack || e)); }
        if (then && g === gen) then();
      };
      if (REAL_SPACES.indexOf(id) !== -1 && PLANT()) {
        PLANT().enter(id, { timeOfDay: "night" }).then(function (h) { if (h) ready(h, true); }).catch(function (e) { console.error("[prologue] " + id + " failed to mount: " + (e && e.stack || e)); });
      } else ready(window.EPIPHANY_PROLOGUE_STANDINS.mount(id, { THREE: THREE, scene: K.scene }), false);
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
        hits.plant_lot_entrance_door = hitAt(props, "plant_lot_entrance_door", 1.4, 2.2, 0.4);
        hits.plant_lot_car_door = hitAt(props, "plant_lot_car_door", 0.3, 1.0, 1.2);
      },
      plant_entrance: function (props) {
        // The display and the flyer are meshes in epi-plant's model (UVs 0..1); empty anchors in a stand-in.
        const disp = meshUnder(node("plant_entrance_time_clock_display"));
        if (disp) { disp.material = new THREE.MeshBasicMaterial({ map: clockTex, toneMapped: false }); }
        else { const c = wp("plant_entrance_time_clock_display"); const f = mesh(new THREE.PlaneGeometry(0.13, 0.05), new THREE.MeshBasicMaterial({ map: clockTex }), props); f.position.set(c.x, c.y, c.z + 0.01); }
        drawClock();
        const fm = meshUnder(node("plant_entrance_flyer"));
        if (fm) { fm.material = mat({ map: flyerTex, roughness: 0.9 }); local.flyer = fm; }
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
        hits.plant_entrance_time_clock = hitAt(props, "plant_entrance_time_clock", 0.4, 0.5, 0.4);
        hits.plant_entrance_locker = hitAt(props, "plant_entrance_locker", 0.7, 1.8, 0.7);
      },
      plant_floor: function (props) {
        const conv = wp("plant_floor_out_conveyor"), tub = wp("plant_floor_tub");
        local.conveyor = [];
        for (let i = 0; i < 5; i++) { const b = mesh(bracketGeo.clone(), bracketMat, props); b.position.set(conv.x - 1.6 + i * 0.4, 0.92, conv.z - 0.05); local.conveyor.push(b); }
        local.tubPos = tub;
        hits.plant_floor_out_conveyor = box(0.6, 0.3, 0.8, 0x000000, conv.x, 1.0, conv.z - 0.1, props); hits.plant_floor_out_conveyor.material.visible = false;
        const an = wp("plant_floor_andon");
        local.andon = [0x2ecc55, 0xe0a020, 0xd03028].map(function (c, i) {
          const m = mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.16, 16), new THREE.MeshStandardMaterial({ color: c, emissive: c, emissiveIntensity: i === 0 ? 2.2 : 0.05 }), props);
          m.position.set(an.x, an.y + i * 0.17, an.z); return m;
        });
        local.linda = person(props, 0x5a2a3a, 1.68); local.linda.position.copy(wp("plant_floor_linda"));
        local.dale = person(props, 0x243a5a, 1.82); local.dale.position.copy(wp("plant_floor_dale_start"));
        // The chair across the desk from Linda, and the seat the player sits in (looking down -z at her).
        const desk = wp("plant_floor_office_desk"), linda = wp("plant_floor_linda");
        const chairZ = desk.z + (desk.z - linda.z) * 0.95;
        box(0.5, 0.06, 0.5, 0x2a2a2e, desk.x, 0.46, chairZ, props); box(0.5, 0.5, 0.06, 0x2a2a2e, desk.x, 0.72, chairZ + 0.25, props);
        local.chairSeat = new THREE.Object3D(); local.chairSeat.position.set(desk.x, 1.18, chairZ); props.add(local.chairSeat);
        local.chairStand = new THREE.Object3D(); local.chairStand.position.set(desk.x - 0.7, 0, chairZ + 0.3); props.add(local.chairStand);
        const ev = wp("plant_floor_envelope");
        local.envelope = box(0.24, 0.006, 0.11, 0xd9c79c, ev.x, ev.y, ev.z, props);
        const bd = wp("plant_floor_badge_drop");
        local.badgeDesk = box(0.054, 0.004, 0.086, 0xe8e8ea, bd.x, bd.y, bd.z, props); local.badgeDesk.visible = false;
        hits.plant_floor_envelope = hitAt(props, "plant_floor_envelope", 0.3, 0.1, 0.2);
        hits.plant_floor_badge_drop = hitAt(props, "plant_floor_badge_drop", 0.4, 0.1, 0.3);
        [[-6, -3], [6, -3], [0, 4], [9, -5]].forEach(function (p) { const l = new THREE.PointLight(0xf0f2ff, 22, 16, 2); l.position.set(conv.x + p[0], 5.0, conv.z + p[1]); props.add(l); });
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
    const flyerTex = K.canvasTex(256, 340, function (g, w, h) {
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
      if (id === "lot") {
        enterSpace("plant_lot", function () { sitLot(true); });
        later(1.0, function () { chain(["n_pro_open", 0.5, "p_pro_early"]); });
      } else if (id === "clock_in") {
        clockText = hhmm(ctx.getState().clockMin);
        const go = function (done) { enterSpace("plant_entrance", done); };
        if (resume) go(); else cut(go);
      } else if (id === "press") {
        local.moved = 0; local.running = true;
        const go = function (done) { enterSpace("plant_floor", done); if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_floor"); };
        if (resume) go(); else cut(go);
      } else if (id === "follow") {
        if (resume) enterSpace("plant_floor");
        local.running = false; local.winding = 0;
        tween(3, function (k) { local.winding = k; });
        if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_stopped");
        later(2, function () { play("p_pro_stopped"); });
        later(3.5, daleComesOver);
      } else if (id === "take_envelope") {
        if (resume) { enterSpace("plant_floor"); placeDaleInOffice(); }
        FP().sitIn(local.chairSeat, local.chairStand, { instant: !!resume, exitKeys: false });
        later(1.2, function () {
          chain(["v_pro_linda_seat", 0.4, "v_pro_linda_cut", 0.4, "v_pro_dale_work", 0.4, "p_pro_eleven", 0.4, "v_pro_linda_envelope"], function () { local.envelopeReady = true; });
        });
      } else if (id === "return_badge") {
        if (resume) { enterSpace("plant_floor"); placeDaleInOffice(); FP().sitIn(local.chairSeat, local.chairStand, { instant: true, exitKeys: false }); local.envelope.visible = false; }
        play("v_pro_linda_badge", function () { local.badgeReady = true; });
      } else if (id === "walk_out") {
        // Off the floor: the state's walk out is three scenes (walk_out, clear_locker, to_car), one per space.
        local.saidDontLook = false;
        if (resume) { enterSpace("plant_floor", function () { local.standing = true; const d = wp("plant_floor_office_door"); FP().setPose({ x: d.x - 0.6, z: d.z, yaw: Math.PI / 2, pitch: 0 }); }); return; }
        chain(["v_pro_dale_sorry", 0.6], function () { FP().exitFocus(); local.standing = true; });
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
    function daleComesOver() {
      const pose = FP().getPose(), me = new THREE.Vector3(pose.x, 0, pose.z);
      const start = local.dale.position.clone(), dir = start.clone().sub(me).setY(0).normalize();
      const stop = me.clone().addScaledVector(dir, 2.0);
      const conv = wp("plant_floor_out_conveyor");
      const around = new THREE.Vector3(conv.x - 3, 0, me.z); // around the line's end, not through it
      walkPerson(local.dale, [around, stop], 1.3, function () {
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
    function item(anchor, label, when, action) {
      const def = K.addItem({ id: "pro_" + anchor, label: label, mesh: new THREE.Object3D(), station: "any", when: function () { return K.isPrologue() && !!hits[anchor] && space && when(); }, action: action });
      Object.defineProperty(def, "mesh", { get: function () { return hits[anchor] || dummy; } });
      anchorItems[anchor] = def;
    }
    const dummy = new THREE.Object3D();
    item("plant_lot_entrance_door", "Door", function () { return phase === "lot" && !FP().isFocused(); }, function () { advance("lot"); });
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
    });
    item("plant_floor_out_conveyor", "Bracket", function () { return phase === "press" && !local.carrying && local.moved < PRESS_N; }, function () {
      local.carrying = true;
      const b = local.conveyor[local.conveyor.length - 1], t = local.tubPos;
      const from = b.position.clone(), to = new THREE.Vector3(t.x - 0.2 + (local.moved % 3) * 0.18, 0.12 + Math.floor(local.moved / 3) * 0.05, t.z - 0.1 + (local.moved % 2) * 0.2);
      tween(0.7, function (k) { const e = ease(k); b.position.lerpVectors(from, to, e); b.position.y += Math.sin(k * Math.PI) * 0.35; b.rotation.z = e * 1.4; }, function () {
        local.conveyor.pop();
        const nb = mesh(bracketGeo.clone(), bracketMat, space.props); nb.position.copy(local.conveyor[0].position).add(new THREE.Vector3(-0.4, 0, 0)); local.conveyor.unshift(nb);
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
    function near(name, r) { const p = FP().getPose(), v = wp(name); return Math.hypot(p.x - v.x, p.z - v.z) < (r || (node(name).userData.radius || 1)); }
    function looksAt(obj, maxDist, maxAngle) {
      const p = new THREE.Vector3(); obj.getWorldPosition(p);
      const eye = K.camera.position; const d = p.clone().sub(eye); const dist = d.length();
      K.camera.getWorldDirection(camDir);
      return dist < maxDist && d.normalize().dot(camDir) > Math.cos(maxAngle);
    }
    function tickZones() {
      if (!space || !FP()) return;
      if (phase === "clock_in" && space.id === "plant_entrance" && !local.saidFlyer && looksAt(local.flyer, 2.5, 0.45)) {
        local.saidFlyer = true;
        play("p_pro_flyer", function () { later(0.6, function () { play("p_pro_nothing"); }); });
      }
      if (phase === "follow" && local.followReady && near("plant_floor_office_door")) { local.followReady = false; advance("follow"); }
      if (phase === "walk_out" && space && space.id === "plant_floor") {
        if (local.standing && !local.saidDontLook && !near("plant_floor_office_desk", 2.6)) { local.saidDontLook = true; play("p_pro_dont_look"); }
        if (local.standing && near("plant_floor_door_entrance")) { local.standing = false; advance("walk_out"); }
      }
      if (phase === "clear_locker" && space && space.id === "plant_entrance") {
        if (!local.saidBadge && local.bagged && near("plant_entrance_time_clock", 2.0)) { local.saidBadge = true; play("p_pro_badge"); }
        if (local.bagged && near("plant_entrance_door_lot")) { local.bagged = false; advance("clear_locker"); }
      }
    }

    // ---------- The drive home, about 24 s ----------
    let drive = null;
    function runDrive(resume) {
      leaveSpace();
      rig.visible = true;
      drive = { t: 0, x: 0, v: 14, gaugeK: 0.42 };
      // sitIn needs open floor at the standing spot, so the rig gets a small walk map of its own.
      const RC = window.EPIPHANY_FP.roomCollision;
      FP().setSpace({ collision: RC(DRIVE[0] - 3, DRIVE[2] - 3, DRIVE[0] + 3, DRIVE[2] + 3), spawn: { x: DRIVE[0] + 1, z: DRIVE[2] + 1, yaw: 0, pitch: 0 } });
      const standBy = new THREE.Object3D(); standBy.position.set(1, 0, 1); rig.add(standBy);
      if (!FP().sitIn(driveSeat, standBy, { instant: true, exitKeys: false })) console.error("[prologue] could not seat the player for the drive");
      if (!resume) later(0.3, fadeIn);
      later(12, function () { play("p_pro_gauge"); });
      later(20, function () { play("p_pro_kidding"); });
      later(23.5, function () { fadeOut(function () { advance("drive"); }); });
    }
    function tickDrive(dt) {
      const d = drive; d.t += dt;
      d.v = d.t < 14 ? 14 : Math.max(0, 14 * (1 - (d.t - 14) / 4));
      d.x += d.v * dt;
      const wrap = function (arr, gap, n) { arr.forEach(function (o, i) { let z = (-i * gap + d.x) % (gap * n); if (z > 6) z -= gap * n; o.position.z = z; }); };
      wrap(dashes, 9, dashes.length); wrap(posts, 22, posts.length); wrap(blocks, 18, blocks.length);
      signal.position.z = -(236 - d.x);
      signal.visible = signal.position.z < -3;
      if (d.t > 8) d.gaugeK = Math.min(0.97, 0.42 + (d.t - 8) * 0.06);
      driveCab.needle.rotation.z = (0.5 - d.gaugeK) * 1.4 * Math.PI; // the dial spans 252 degrees, C at lower left
      driveCab.group.position.y = Math.sin(d.t * 17) * 0.0025 * (d.v / 14) + (d.v === 0 ? Math.sin(d.t * 31) * 0.0012 : 0);
      steam.forEach(function (p) {
        if (d.t < 18) { p.s.material.opacity = 0; return; }
        p.t += dt;
        if (p.t > 2.6) p.t = 0;
        const k = Math.max(0, p.t) / 2.6;
        p.s.position.set(0.35 + Math.sin(p.t * 7 + p.s.id) * 0.3, -0.32 + k * 1.1, -2.15 + k * 0.6);
        p.s.scale.setScalar(0.25 + k * 0.9);
        p.s.material.opacity = Math.min(0.55, (d.t - 18) * 0.3) * Math.sin(k * Math.PI);
      });
    }

    K.onTick(function (dt, elapsed) {
      if (!K.isPrologue()) return;
      tickZones();
      if (space && space.id === "plant_floor" && local.andon) {
        const speed = local.running ? 1 : Math.max(0, 1 - (local.winding || 0));
        local.andon[0].material.emissiveIntensity = phase === "press" ? 2.2 : 0.05;
        local.andon[1].material.emissiveIntensity = phase !== "press" && speed < 0.05 ? 1.6 + Math.sin(elapsed * 6) * 0.6 : 0.05;
        if (phase === "press" && local.running && !local.carrying) {
          const lead = local.conveyor[local.conveyor.length - 1], conv = wp("plant_floor_out_conveyor");
          if (lead.position.x < conv.x - 0.1) local.conveyor.forEach(function (b) { b.position.x += dt * 0.18 * speed; });
        }
      }
      if (drive && phase === "drive") tickDrive(dt);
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
      alive = false; gen++; phase = null; drive = null;
      leaveSpace();
      syncItems();
      ctx.scene.remove(rig);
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
        list.push({ id: it.id, prologue: true, label: it.label, mesh: m, action: it.action,
          hitDistance: function (rc) { const h = rc.intersectObject(m, true)[0]; return h ? h.distance : Infinity; } });
      });
    }
    let runT = 0;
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
      return { phase: phase, space: space ? space.id : (drive ? "car" : null), waitingFor: waitingFor(), voiceLog: voiceLog.slice(), t: Math.round(runT * 10) / 10, tweens: tweens.length, carrying: !!local.carrying, seated: !!(FP() && FP().isFocused()), moved: local.moved,
        ready: { follow: !!local.followReady, envelope: !!local.envelopeReady, badge: !!local.badgeReady, bagged: !!local.bagged },
        pose: pose ? { x: Math.round(pose.x * 100) / 100, z: Math.round(pose.z * 100) / 100 } : null, drive: drive ? Math.round(drive.t * 10) / 10 : null };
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
    // True while the player is in a space the game's own gates do not know: a stand-in room or the drive.
    const ownsView = function () { return alive && (!!drive || !!(space && !space.real)); };
    return { update: update, dispose: dispose, view: view, ownsView: ownsView, isAlive: function () { return alive; } };
  }

  window.EPIPHANY_PROLOGUE = { create: create };
})();
