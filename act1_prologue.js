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
  // The drive home: cruise, then brake to stop cleanly before the stop line at the red light (meters, seconds).
  const CRUISE = 14, CRUISE_SEC = 14, BRAKE_SEC = 4, DRIVE_STOP_BACK = 6.5;
  // The short shift (Tim, 2026-12-11): brackets per run, with a clock jump between runs. The third run ends when the
  // line is stopped for the all-hands.
  const PRESS_RUNS = { press: 14, press_2: 14, press_3: 10 }; // about 2 minutes of play
  const isPress = function (id) { return PRESS_RUNS[id] !== undefined; };
  // Phases after the all-hands has been called: the crowd stands in the break area.
  const AFTER_CALL = ["all_hands", "follow", "take_envelope", "return_badge", "walk_out"];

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
      if (local.clockFocus) { local.clockFocus = false; if (FP() && FP().isFocused()) FP().exitFocus(); }
      if (FP() && FP().setDynamicColliders) FP().setDynamicColliders(null);
      if (drive && drive.tempLamp && drive.tempLamp.parent) drive.tempLamp.parent.remove(drive.tempLamp);
      if (drive && drive.tempLampLight && drive.tempLampLight.parent) drive.tempLampLight.parent.remove(drive.tempLampLight);
      if (!space) return;
      if (space.plant) PLANT().exit(); else space.mount.dispose();
      K.scene.remove(space.props);
      Object.keys(hits).forEach(function (k) { delete hits[k]; });
      people.length = 0; local.people = {};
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
        if (FP() && FP().setDynamicColliders) FP().setDynamicColliders(getPeopleColliders);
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
        if (phase === "locker_room") buildLockerCrew(props);
      },
      plant_floor: function (props) {
        const M = space.mount, real = space.real;
        // The out-conveyor: brackets ride from the part spawn toward the conveyor's end (the stand-in has only its end).
        const conv = wp("plant_floor_out_conveyor"), tub = wp("plant_floor_tub");
        const end = node("plant_floor_conveyor_end") ? wp("plant_floor_conveyor_end") : conv.clone().add(new THREE.Vector3(-0.1, 0.92 - conv.y, -0.05));
        const from = node("plant_floor_part_spawn") ? wp("plant_floor_part_spawn") : end.clone().add(new THREE.Vector3(-1.6, 0, 0));
        local.convEnd = end; local.convDir = end.clone().sub(from).setY(0).normalize();
        local.conveyor = [];
        for (let i = 0; i < 5; i++) { const b = mesh(bracketGeo.clone(), bracketMat, props); b.position.copy(end).addScaledVector(local.convDir, -(4 - i) * 0.42 - 0.16); b.position.y = end.y - 0.009; local.conveyor.push(b); }
        // A tub more than 4 m from the line is a misplaced node: put the brackets beside the station instead.
        local.tubPos = tub.distanceTo(end) < 4 ? tub : wp("plant_floor_station").add(new THREE.Vector3(local.convDir.z, 0, -local.convDir.x).multiplyScalar(0.8)).setY(0);
        hits.plant_floor_out_conveyor = box(0.6, 0.3, 0.8, 0x000000, end.x - 0.12, end.y + 0.08, end.z, props); hits.plant_floor_out_conveyor.material.visible = false;
        // The andon and the presses: epi-plant's controls on the real floor, lit cylinders on the stand-in.
        if (M.setAndon) local.andonCtl = M;
        else {
          const an = wp("plant_floor_andon");
          local.andon = [0x2ecc55, 0xe0a020, 0xd03028].map(function (c, i) {
            const m = mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.16, 16), new THREE.MeshStandardMaterial({ color: c, emissive: c, emissiveIntensity: i === 0 ? 2.2 : 0.05 }), props);
            m.position.set(an.x, an.y + i * 0.17, an.z); return m;
          });
        }
        // Linda (the seated figure, in her chair facing the player's) and Dale are crew_workers.glb people.
        local.people = {};
        if (meshUnder(node("plant_floor_linda"))) local.linda = node("plant_floor_linda");
        else {
          const lp = wp("plant_floor_linda").setY(0), cp = node("plant_floor_office_chair_player") ? wp("plant_floor_office_chair_player") : wp("plant_floor_office_desk");
          local.linda = figure(props, "linda", lp, Math.atan2(cp.x - lp.x, cp.z - lp.z));
          local.people.linda = local.linda;
        }
        local.dale = figure(props, "dale", wp("plant_floor_dale_start").setY(0), 0);
        local.people.dale = local.dale;
        // During the shift three of the crew work the other presses; after the all-hands is called, the crowd stands
        // in the break area.
        if (isPress(phase)) {
          [["marek", "plant_floor_coworker_1"], ["devon", "plant_floor_coworker_2"], ["hector", "plant_floor_coworker_3"]].forEach(function (c) {
            if (node(c[1])) local.people[c[0]] = figure(props, c[0], wp(c[1]).setY(0), Math.PI);
          });
        } else { local.running = false; local.winding = 1; }
        if (AFTER_CALL.indexOf(phase) !== -1) buildCrowd(props, false);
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
    // ---------- People: crew_workers.glb figures; a capsule stands in until the file has loaded ----------
    // ctx.crew() starts the load and returns the file's root once it is ready. The worker bodies stand facing +z; the
    // executive bodies are seated (Linda keeps the pose; Glen is stood up). Extras are the same bodies in other colors.
    const CREW = {
      stan: { node: "worker_mechanic", scale: 1.04, idle: "crossed" },
      devon: { node: "worker_machinist_young", scale: 0.98, idle: "hip_rest" },
      marek: { node: "worker_packer", scale: 0.97, idle: "relaxed" },
      hector: { node: "worker_carpenter", scale: 1.0, idle: "clasped" },
      dale: { node: "worker_machinist", scale: 1.03, idle: "relaxed" },
      glen: { node: "investor_exec_m", scale: 1.0, stand: true },
      linda: { node: "investor_exec_f", scale: 1.0 },
      extra_a: { node: "worker_carpenter", scale: 1.04, tint: 0x4d6b7c, idle: "crossed" },
      extra_b: { node: "worker_mechanic", scale: 0.95, tint: 0x988f72, idle: "hip_rest" },
      extra_c: { node: "worker_packer", scale: 0.94, tint: 0xa47c62, idle: "relaxed" },
      extra_d: { node: "worker_machinist_young", scale: 0.94, tint: 0x7e545e, idle: "clasped" }
    };
    const FABRIC = /flannel|shirt|jacket|hoodie|canvas|cargo|pants|vest|worksuit|sweater|trouser/;
    // Relaxed standing idle pose presets (glTF +Z forward, +Y up, +X left; all bones rest at identity).
    // Uses YXZ Euler order on arms so Rx swings a hanging limb forward (+Z) and Ry then folds it cleanly across the chest.
    const IDLE_POSES = {
      // Arms hanging naturally at sides with slight shoulder drop, soft elbow bend, clear of thighs, gentle finger curl.
      relaxed: {
        hips: [0, 0, 0.014], spine03: [0.02, 0.02, -0.014],
        clavicle_l: [0, 0, -0.03], clavicle_r: [0, 0, 0.03],
        upperarm01_l: [-0.04, 0, -0.02], lowerarm01_l: [-0.20, -0.08, 0.03], wrist_l: [0, 0, -0.06],
        upperarm01_r: [0.03, 0, 0.02], lowerarm01_r: [-0.16, 0.08, -0.03], wrist_r: [0, 0, 0.06],
        upperleg01_l: [-0.02, 0, 0.005], lowerleg01_l: [0.04, 0, 0],
        fingerCurl: 0.22
      },
      // Arms folded across the chest (natural waiting/listening stance; YXZ bends elbows forward then sweeps inward).
      crossed: {
        hips: [0, 0, -0.015], spine03: [-0.03, -0.02, 0.015],
        clavicle_l: [0, 0.06, -0.02], clavicle_r: [0, -0.06, 0.02],
        upperarm01_l: [-0.34, -0.10, 0.08], lowerarm01_l: [-1.18, -1.28, 0.14], wrist_l: [0.05, 0, -0.14],
        upperarm01_r: [-0.40, 0.10, -0.09], lowerarm01_r: [-1.26, 1.30, -0.14], wrist_r: [0.05, 0, 0.14],
        upperleg01_r: [-0.03, 0, -0.005], lowerleg01_r: [0.05, 0, 0],
        fingerCurl: 0.30
      },
      // One hand resting casually on the hip/belt, other arm hanging relaxed clear of the thigh.
      hip_rest: {
        hips: [0, -0.02, 0.016], spine03: [0.01, 0.03, -0.016],
        clavicle_l: [0, -0.03, 0.03], clavicle_r: [0, 0, 0.03],
        upperarm01_l: [0.12, -0.10, 0.34], lowerarm01_l: [-0.62, -0.92, -0.42], wrist_l: [0.06, 0, 0.22],
        upperarm01_r: [-0.03, 0, 0.02], lowerarm01_r: [-0.18, 0.08, -0.03], wrist_r: [0, 0, 0.06],
        upperleg01_l: [-0.03, 0.02, 0.01], lowerleg01_l: [0.05, 0, 0],
        fingerCurl: 0.24
      },
      // Hands loosely clasped in front of the waist.
      clasped: {
        hips: [0, 0.015, -0.012], spine03: [0.025, -0.015, 0.012],
        clavicle_l: [0, 0.04, -0.02], clavicle_r: [0, -0.04, 0.02],
        upperarm01_l: [-0.14, -0.06, 0.04], lowerarm01_l: [-0.74, -0.62, 0.04], wrist_l: [-0.06, 0, -0.08],
        upperarm01_r: [-0.16, 0.06, -0.04], lowerarm01_r: [-0.78, 0.62, -0.04], wrist_r: [-0.06, 0, 0.08],
        upperleg01_r: [-0.02, -0.02, -0.005], lowerleg01_r: [0.04, 0, 0],
        fingerCurl: 0.26
      }
    };
    const ARM_YXZ = { upperarm01_l: true, lowerarm01_l: true, upperarm01_r: true, lowerarm01_r: true };
    const IDLE_BONES = [
      "hips", "spine03", "spine02", "spine01",
      "clavicle_l", "clavicle_r",
      "upperarm01_l", "lowerarm01_l", "wrist_l",
      "upperarm01_r", "lowerarm01_r", "wrist_r",
      "upperleg01_l", "lowerleg01_l", "foot_l",
      "upperleg01_r", "lowerleg01_r", "foot_r"
    ];
    function curlFingers(b, amt) {
      ["l", "r"].forEach(function (sd) {
        const sgn = sd === "l" ? -1 : 1;
        for (let f = 2; f <= 5; f++) {
          const w = 0.8 + (f - 2) * 0.12;
          const b1 = b["finger" + f + "_1_" + sd], b2 = b["finger" + f + "_2_" + sd];
          if (b1) b1.rotation.z = sgn * amt * w;
          if (b2) b2.rotation.z = sgn * amt * w * 0.85;
        }
      });
    }
    function applyIdlePose(g) {
      const b = g.userData.bones;
      if (!b) return;
      const def = CREW[g.userData.who];
      if (!def || def.stand || g.userData.who === "linda" || g.userData.seatY !== undefined) return;
      const preset = IDLE_POSES[g.userData.idlePose || def.idle || "relaxed"] || IDLE_POSES.relaxed;
      for (let i = 0; i < IDLE_BONES.length; i++) {
        const k = IDLE_BONES[i], bn = b[k];
        if (!bn) continue;
        if (ARM_YXZ[k]) bn.rotation.order = "YXZ";
        const r = preset[k];
        if (r) bn.rotation.set(r[0], r[1], r[2]);
        else bn.rotation.set(0, 0, 0);
      }
      curlFingers(b, preset.fingerCurl || 0.22);
      g.userData.idleBase = preset;
    }
    const NPC_RADIUS = 0.26;
    const people = []; // every figure in the current space
    const npcColliders = [];
    const tmpNpcPos = new THREE.Vector3();
    function isShownObj(o) { for (let x = o; x; x = x.parent) if (!x.visible) return false; return true; }
    // Live capsule colliders for all visible NPCs in the active space (fed to fp_controls.js).
    function getPeopleColliders() {
      npcColliders.length = 0;
      if (!space) return npcColliders;
      for (let i = 0; i < people.length; i++) {
        const g = people[i];
        if (!g || !g.parent || !isShownObj(g)) continue;
        g.getWorldPosition(tmpNpcPos);
        npcColliders.push({
          x: tmpNpcPos.x,
          z: tmpNpcPos.z,
          radius: NPC_RADIUS,
          moving: !!g.userData.walking,
          dirX: g.userData.dirX || 0,
          dirZ: g.userData.dirZ || 0
        });
      }
      if (local.linda && people.indexOf(local.linda) === -1 && local.linda.parent && isShownObj(local.linda)) {
        local.linda.getWorldPosition(tmpNpcPos);
        npcColliders.push({ x: tmpNpcPos.x, z: tmpNpcPos.z, radius: NPC_RADIUS, moving: false, dirX: 0, dirZ: 0 });
      }
      return npcColliders;
    }
    const crewRoot = function () { return ctx.crew ? ctx.crew() : null; };
    function figure(parent, who, at, yaw) {
      const g = new THREE.Group(); g.name = "prologue_" + who; parent.add(g);
      g.position.copy(at); g.rotation.y = yaw || 0;
      g.userData.who = who; g.userData.headYaw = 0;
      people.push(g);
      if (!dress(g)) g.userData.stub = person(g, 0x3a4a5a, 1.76);
      return g;
    }
    // A skinned clone with its own skeleton (Object3D.clone would keep the template's bones).
    function cloneSkinned(src) {
      const clone = src.clone(true), map = new Map(), pairs = [];
      (function walk(a, b) {
        if (a.isBone) map.set(a, b);
        if (a.isSkinnedMesh) pairs.push([a, b]);
        for (let i = 0; i < Math.min(a.children.length, b.children.length); i++) walk(a.children[i], b.children[i]);
      })(src, clone);
      pairs.forEach(function (pr) {
        const sk = pr[0].skeleton; if (!sk) return;
        pr[1].bind(own(new THREE.Skeleton(sk.bones.map(function (b) { return map.get(b) || b; }), sk.boneInverses.map(function (m) { return m.clone(); }))), pr[0].bindMatrix);
      });
      return clone;
    }
    // Puts the figure's body in once the file has loaded; false until then.
    function dress(g) {
      if (g.userData.body) return true;
      const def = CREW[g.userData.who], root = crewRoot(), src = root && def ? root.getObjectByName(def.node) : null;
      if (!src) return false;
      if (g.userData.stub) { g.remove(g.userData.stub); g.userData.stub = null; }
      const body = cloneSkinned(src), bones = {};
      body.scale.setScalar(def.scale || 1);
      body.traverse(function (o) {
        // GLTFLoader suffixes repeated names (upperleg01_l_3): every body has the same bone names.
        if (o.isBone) { const k = o.name.replace(/_\d+$/, ""); if (!bones[k]) bones[k] = o; }
        if (!o.isMesh) return;
        o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false;
        const tint = function (m) {
          if (!m || !FABRIC.test(m.name || "") || !m.color) return m;
          const c = own(m.clone()); c.color.multiply(new THREE.Color(def.tint)); return c;
        };
        if (def.tint) o.material = Array.isArray(o.material) ? o.material.map(tint) : tint(o.material);
      });
      g.add(body); g.userData.body = body; g.userData.bones = bones;
      if (g.userData.idleSeed === undefined) g.userData.idleSeed = (people.indexOf(g) + 1) * 1.37;
      if (def.stand) standUp(g);
      else if (g.userData.seatY !== undefined) sitDown(g);
      else applyIdlePose(g);
      return true;
    }
    // A standing body sat down on a bench (seat height seatY): thighs forward from the hips, shins down from the
    // knees, relaxed hands resting near the thighs, and the hips lowered onto the seat.
    function sitDown(g) {
      const b = g.userData.bones;
      if (!b.upperleg01_l) return;
      ["l", "r"].forEach(function (sd) {
        const sgn = sd === "l" ? 1 : -1;
        if (b["upperleg01_" + sd]) b["upperleg01_" + sd].rotation.set(-1.45, 0, sgn * 0.05);
        if (b["lowerleg01_" + sd]) b["lowerleg01_" + sd].rotation.set(1.45, 0, 0);
        if (b["upperarm01_" + sd]) b["upperarm01_" + sd].rotation.set(-0.28, -sgn * 0.14, -sgn * 0.10);
        if (b["lowerarm01_" + sd]) b["lowerarm01_" + sd].rotation.set(-0.62, -sgn * 0.24, -sgn * 0.08);
      });
      if (b.spine03) b.spine03.rotation.set(0.08, 0, 0);
      curlFingers(b, 0.28);
      g.updateMatrixWorld(true);
      const hip = b.upperleg01_l.getWorldPosition(new THREE.Vector3()), o = g.getWorldPosition(new THREE.Vector3());
      g.userData.body.position.y += o.y + g.userData.seatY + 0.1 - hip.y;
    }
    // The seated body stood up: the thighs swing down from the hips and the shins back under the knees (the bones'
    // rest rotations are identity in the figure's frame), then the body drops until its feet are on the floor.
    function standUp(g) {
      const b = g.userData.bones;
      ["l", "r"].forEach(function (sd) {
        const sgn = sd === "l" ? 1 : -1;
        if (b["upperleg01_" + sd]) b["upperleg01_" + sd].rotation.set(1.34, 0, sgn * 0.02);
        if (b["lowerleg01_" + sd]) b["lowerleg01_" + sd].rotation.set(-1.34, 0, 0);
      });
      if (!b.foot_l) return;
      g.updateMatrixWorld(true);
      const f = b.foot_l.getWorldPosition(new THREE.Vector3()), o = g.getWorldPosition(new THREE.Vector3());
      g.userData.body.position.y += o.y + 0.08 - f.y;
    }
    // Multi-joint procedural walk cycle: hip swing, natural swing/stance knee flexion, ankle roll,
    // counter-swinging arms with dynamic elbow bend, and torso/pelvis counter-twist. amt=0 restores idle pose.
    function stride(g, ph, amt) {
      const b = g.userData.bones; if (!b || CREW[g.userData.who].stand) return;
      if (amt <= 0.001) {
        applyIdlePose(g);
        return;
      }
      ["l", "r"].forEach(function (sd) {
        const sgn = sd === "l" ? 1 : -1;
        const p = sd === "l" ? ph : ph + Math.PI;
        const sp = Math.sin(p);
        // Thigh swings forward (-X) during swing and extends backward (+X) at push-off.
        const hipX = (-sp * 0.50 - 0.04) * amt;
        // Knee bends (+X) cleanly during swing clearance and cushions subtly on stance heel-strike.
        const swingKnee = Math.pow(Math.max(0, Math.cos(p - 0.55)), 1.5) * 0.86;
        const stanceKnee = Math.pow(Math.max(0, Math.sin(p - 1.1)), 2.0) * 0.16;
        const kneeX = (0.06 + swingKnee + stanceKnee) * amt;
        // Foot dorsiflexes (-X) at heel strike and plantarflexes (+X) pushing off the trailing toe.
        const footX = (-sp * 0.24 + Math.max(0, -Math.sin(p + 0.35)) * 0.26) * amt;
        // Arm counter-swings opposite the same-side leg with natural dynamic elbow flexion, clear of hips.
        const armX = (sp * 0.44 - 0.03) * amt;
        const elbowX = -(0.28 + 0.36 * Math.max(0, -sp)) * amt;
        if (b["upperleg01_" + sd]) b["upperleg01_" + sd].rotation.set(hipX, 0, sgn * 0.015);
        if (b["lowerleg01_" + sd]) b["lowerleg01_" + sd].rotation.set(kneeX, 0, 0);
        if (b["foot_" + sd]) b["foot_" + sd].rotation.set(footX, 0, 0);
        if (b["clavicle_" + sd]) b["clavicle_" + sd].rotation.set(0, -sgn * sp * 0.04 * amt, -sgn * 0.02);
        if (b["upperarm01_" + sd]) { b["upperarm01_" + sd].rotation.order = "YXZ"; b["upperarm01_" + sd].rotation.set(armX, -sgn * 0.04 * amt, -sgn * 0.015); }
        if (b["lowerarm01_" + sd]) { b["lowerarm01_" + sd].rotation.order = "YXZ"; b["lowerarm01_" + sd].rotation.set(elbowX, -sgn * 0.08 * amt, sgn * 0.02); }
        if (b["wrist_" + sd]) b["wrist_" + sd].rotation.set(0, 0, -sgn * 0.05);
      });
      const tw = Math.sin(ph) * amt, sw = Math.cos(ph) * amt;
      if (b.hips) b.hips.rotation.set(0, tw * 0.085, sw * 0.038);
      if (b.spine03) b.spine03.rotation.set(0.05 * amt, -tw * 0.11, -sw * 0.038);
      if (b.spine02) b.spine02.rotation.set(0.02 * amt, -tw * 0.04, 0);
      if (b.spine01) b.spine01.rotation.set(0, -tw * 0.05, 0);
      curlFingers(b, 0.22);
    }
    // Who is talking: the others turn their heads to the speaker; a line to Roger turns everyone to the player.
    const SPEAKER = { "Stan Dombrowski": "stan", "Devon Price": "devon", "Marek Nowak": "marek", "Hector Ruiz": "hector", "Glen Whitlock": "glen", "Dale Pruitt": "dale", "Linda Marsh": "linda" };
    // Where a crew line is heard from (game.html's opts.at): the speaker's head, following them as they move. Only the
    // locker room talk and the all-hands reactions (epi-narrator's mix); the manager, the PA and the office stay centered.
    function voiceAt(id) {
      if (!/^v_(lk|ah)_/.test(id) || /^v_ah_mgr_/.test(id)) return null;
      const line = STORY.LINES[id], sp = line && local.people && local.people[SPEAKER[line.speaker]];
      if (!sp) return null;
      const v = new THREE.Vector3();
      return function () { sp.getWorldPosition(v); v.y += sp.userData.seatY !== undefined ? 1.2 : 1.6; return v; };
    }
    function focusOn(id) {
      const line = STORY.LINES[id], ppl = local.people || {}, sp = line && ppl[SPEAKER[line.speaker]];
      if (!sp) return;
      const toRoger = /_rog$/.test(id);
      const spAt = sp.getWorldPosition(new THREE.Vector3());
      Object.keys(ppl).forEach(function (k) {
        const g = ppl[k];
        if (k === "dale" && local.dalePinned) return; // walking over to Roger
      if (id === "v_pa_allhands") return; // the PA is not Dale in the room
        if (g.getWorldPosition(new THREE.Vector3()).distanceTo(spAt) > 9) return; // out of earshot
        g.userData.lookAt = toRoger ? "player" : g === sp ? (g.userData.center || null) : sp;
      });
      if (toRoger) sp.userData.faceYaw = yawFrom(sp, camPos());
    }
    const camPos = function () { return K.camera.position; };
    function yawFrom(g, p) { const o = g.getWorldPosition(new THREE.Vector3()); return Math.atan2(p.x - o.x, p.z - o.z); }
    const wrapA = function (a) { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };
    const tmpLook = new THREE.Vector3();
    function tickPeople(dt) {
      for (let i = 0; i < people.length; i++) {
        const g = people[i];
        if (!g.userData.body && !dress(g)) continue;
        if (g.userData.faceYaw !== undefined && !g.userData.walking) {
          const d = wrapA(g.userData.faceYaw - g.rotation.y), st = 2.5 * dt;
          g.rotation.y += Math.abs(d) < st ? d : Math.sign(d) * st;
        }
        const b = g.userData.bones;
        if (b && !g.userData.walking) {
          const sd = g.userData.idleSeed || 0;
          const breath = Math.sin(runT * (1.28 + (sd % 0.35)) + sd);
          const sway = Math.sin(runT * (0.36 + (sd % 0.14)) + sd * 1.7);
          const base = g.userData.idleBase;
          if (b.spine02) b.spine02.rotation.x = breath * 0.016;
          if (base) {
            if (b.hips) b.hips.rotation.z = (base.hips ? base.hips[2] : 0) + sway * 0.014;
            if (b.spine03) {
              b.spine03.rotation.z = (base.spine03 ? base.spine03[2] : 0) - sway * 0.012;
              b.spine03.rotation.y = (base.spine03 ? base.spine03[1] : 0) + sway * 0.018;
            }
            if (b.clavicle_l) b.clavicle_l.rotation.z = (base.clavicle_l ? base.clavicle_l[2] : 0) + breath * 0.008;
            if (b.clavicle_r) b.clavicle_r.rotation.z = (base.clavicle_r ? base.clavicle_r[2] : 0) - breath * 0.008;
          } else if (CREW[g.userData.who] && CREW[g.userData.who].stand && b.spine03) {
            b.spine03.rotation.z = -sway * 0.012;
          }
        }
        const head = b && b.head; if (!head) continue;
        const t = g.userData.lookAt === "player" ? camPos() : g.userData.lookAt && g.userData.lookAt.isObject3D ? g.userData.lookAt.getWorldPosition(tmpLook) : g.userData.lookAt;
        let want = 0;
        if (t) { const o = g.getWorldPosition(new THREE.Vector3()); want = Math.max(-0.75, Math.min(0.75, wrapA(Math.atan2(t.x - o.x, t.z - o.z) - g.rotation.y))); }
        g.userData.headYaw += (want - g.userData.headYaw) * Math.min(1, dt * 4);
        head.rotation.y = g.userData.headYaw;
      }
    }

    // ---------- The locker room (ACT1_STORY.md section 14.1) ----------
    // Four of the first shift stand between the lockers and the bench, in a loose ring about 3 m in from Roger's locker
    // (epi-plant's plant_locker_talk_0..3 marks, when the room has them).
    // epi-plant's marks: plant_locker_talk_0 is a bench seat (Marek, tying his boots), 1 to 3 stand, all facing
    // plant_locker_talk_center.
    function buildLockerCrew(props) {
      const lk = wp("plant_entrance_locker");
      const c = node("plant_locker_talk_center") ? wp("plant_locker_talk_center").setY(0) : new THREE.Vector3(lk.x - 2.9, 0, lk.z - 1.6);
      const spots = { marek: [0.85, 0.6], stan: [0.75, -0.55], devon: [-0.7, -0.6], hector: [-0.8, 0.45] };
      local.people = {};
      Object.keys(spots).forEach(function (who, i) {
        const mk = node("plant_locker_talk_" + i);
        const at = mk ? wp("plant_locker_talk_" + i).setY(0) : new THREE.Vector3(c.x + spots[who][0], 0, c.z + spots[who][1]);
        const g = figure(props, who, at, Math.atan2(c.x - at.x, c.z - at.z));
        if (mk && mk.userData.seat) { g.userData.seatY = isFinite(mk.userData.seatY) ? mk.userData.seatY : 0.46; if (g.userData.body) sitDown(g); }
        g.userData.center = c.clone().setY(1.6); local.people[who] = g;
      });
      local.talkCenter = c;
    }
    // About 75 s of talk; it ends with Stan asking Roger, then Roger's thought, and the locker opens to him.
    function startLockerTalk() {
      chain(["v_lk_stan_doughnuts", 0.3, "v_lk_devon_contract", 0.4, "v_lk_marek_suits", 0.5, "v_lk_hector_house", 0.4,
        "v_lk_stan_bathrooms", 0.5, "v_lk_devon_quarter", 0.4, "v_lk_marek_four", 0.6, "p_lk_suits", 0.4,
        "v_lk_hector_friday", 0.3, "v_lk_marek_friday", 0.8, "v_lk_stan_rog", 0.5, "v_lk_marek_coffee", 0.6, "p_lk_doughnuts",
        function () {
          const ppl = local.people || {};
          Object.keys(ppl).forEach(function (k) { const g = ppl[k]; g.userData.lookAt = g.userData.center || null; });
          if (ppl.stan && local.talkCenter) ppl.stan.userData.faceYaw = yawFrom(ppl.stan, local.talkCenter);
        }], function () { local.talkDone = true; });
    }

    // ---------- The all-hands, in the floor's break area by the water cooler ----------
    // The plant manager on a pallet with his back to the south wall; the crowd in two loose rows facing him; the
    // player's spot at the back. epi-plant's plant_floor_allhands_stage when the floor has it.
    // Arranged so no two figures sharing a base archetype stand side-by-side or directly behind one another.
    const CROWD = [
      ["extra_d", 2.9, -0.75], ["extra_a", 2.9, -0.25], ["extra_b", 2.9, 0.25], ["extra_c", 2.9, 0.75],
      ["marek", 4.4, -0.55], ["stan", 4.4, -0.18], ["hector", 4.4, 0.2], ["devon", 4.4, 0.58], ["dale", 3.4, 1.25]
    ];
    // epi-plant's marks when the floor has them: plant_floor_allhands_stage (on its pallets, userData.standY),
    // plant_floor_allhands_crowd_0..7 (two arcs; the extras take the front one), _player and _zone.
    function stageAt() {
      if (node("plant_floor_allhands_stage")) return wp("plant_floor_allhands_stage").setY(0);
      return wp("plant_floor_office_door").add(new THREE.Vector3(-13.9, 0, 0.65)).setY(0);
    }
    const crowdSpot = function (S, r, a) { return new THREE.Vector3(S.x + Math.sin(a) * r, 0, S.z - Math.cos(a) * r); };
    function playerSpot() { return node("plant_floor_allhands_player") ? wp("plant_floor_allhands_player").setY(0) : crowdSpot(stageAt(), 6.0, 0.08); }
    const CROWD_MARK = { extra_d: 0, extra_a: 1, extra_b: 2, extra_c: 3, marek: 4, stan: 5, hector: 6, devon: 7 };
    function crowdAt(S, c) {
      const i = CROWD_MARK[c[0]], mk = "plant_floor_allhands_crowd_" + i;
      if (i !== undefined && node(mk)) return wp(mk).setY(0);
      if (c[0] === "dale" && node("plant_floor_allhands_crowd_0")) {
        // Beside the crowd on the office's side, a step back from the front arc.
        const toCrowd = wp("plant_floor_allhands_crowd_0").sub(S).setY(0), side = new THREE.Vector3(-toCrowd.z, 0, toCrowd.x).normalize();
        const office = wp("plant_floor_office_door").sub(S); if (side.dot(office) < 0) side.negate();
        return S.clone().add(toCrowd.multiplyScalar(0.9)).addScaledVector(side, 3.2);
      }
      return crowdSpot(S, c[1], c[2]);
    }
    // walk: the crew already on the floor walk over from where they are (the PA has just called them).
    function buildCrowd(props, walk) {
      const S = stageAt(), mark = node("plant_floor_allhands_stage");
      local.stage = S;
      let standY = 0.14;
      if (mark) {
        const pal = node("plant_floor_allhands_pallets");
        standY = isFinite(mark.userData.standY) ? mark.userData.standY : pal && isFinite(pal.userData.standY) ? pal.userData.standY : 0.276;
        local.pallet = pal || mark;
      } else local.pallet = box(1.2, 0.14, 1.0, 0x8a6a42, S.x, 0.07, S.z, props, { roughness: 0.95 });
      const mid = new THREE.Vector3(); let n = 0;
      CROWD.forEach(function (c) { if (c[0] !== "dale") { mid.add(crowdAt(S, c)); n++; } });
      mid.divideScalar(n);
      const glen = figure(props, "glen", new THREE.Vector3(S.x, standY, S.z), Math.atan2(mid.x - S.x, mid.z - S.z));
      glen.userData.center = mid.clone().setY(1.6);
      local.people.glen = glen;
      CROWD.forEach(function (c) {
        const at = crowdAt(S, c), yaw = Math.atan2(S.x - at.x, S.z - at.z);
        let g = local.people[c[0]];
        if (g && walk) {
          walkPerson(g, [at], c[0] === "dale" ? 1.4 : 1.25, function () { g.userData.faceYaw = yaw; g.userData.lookAt = glen; });
          return;
        }
        if (g) { g.position.copy(at); g.rotation.y = yaw; } else g = local.people[c[0]] = figure(props, c[0], at, yaw);
        g.userData.faceYaw = yaw; g.userData.lookAt = glen;
      });
    }
    function startSpeech() {
      chain(["v_ah_mgr_morning", 0.4, "v_ah_mgr_year", 0.4, "v_ah_mgr_leaner", 0.5, "v_ah_mgr_staffing", 0.6, "v_ah_mgr_thanks", 1.0,
        "v_ah_marek", 0.5, "v_ah_hector", 0.3, "v_ah_stan", 0.8, "p_ah_who", 0.6], daleComesOver);
    }
    function lineStops() {
      local.running = false; local.winding = 0;
      tween(3, function (k) { local.winding = k; });
      if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_stopped");
      later(2, function () { play("p_pro_stopped"); });
      later(4.5, function () { play("v_pa_allhands", function () { later(0.6, function () { advance("press_3"); }); }); });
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
      g.font = "20px sans-serif"; g.fillText("Friday, 9:00 AM", w / 2, 150); g.fillText("Floor break area", w / 2, 180);
      g.font = "16px sans-serif"; g.fillText("Attendance required", w / 2, 250); g.fillText("Management", w / 2, 300);
    });
    // Stamped cold-rolled steel L-bracket (150 x 86 x 72 mm, 4 mm sheet) with punched bolt holes, return lip, and side gussets.
    const bracketGeo = (function () {
      const parts = [];
      const addPart = function (g) { parts.push(g.index ? g.toNonIndexed() : g); };
      // Horizontal base flange with two punched mounting holes.
      const base = new THREE.Shape();
      base.moveTo(-0.075, -0.043); base.lineTo(0.075, -0.043); base.lineTo(0.075, 0.043); base.lineTo(-0.075, 0.043); base.closePath();
      [-0.022, 0.022].forEach(function (hz) { const h = new THREE.Path(); h.absarc(0.022, hz, 0.0085, 0, Math.PI * 2, true); base.holes.push(h); });
      const baseG = new THREE.ExtrudeGeometry(base, { depth: 0.004, bevelEnabled: true, bevelThickness: 0.0008, bevelSize: 0.0008, bevelSegments: 1 });
      baseG.rotateX(Math.PI / 2); baseG.translate(0, 0.0048, 0);
      addPart(baseG);
      // Vertical mounting flange with tapered top shoulders and a punched center bolt hole.
      const vert = new THREE.Shape();
      vert.moveTo(-0.043, 0); vert.lineTo(0.043, 0); vert.lineTo(0.043, 0.056); vert.lineTo(0.028, 0.072); vert.lineTo(-0.028, 0.072); vert.lineTo(-0.043, 0.056); vert.closePath();
      const vh = new THREE.Path(); vh.absarc(0, 0.042, 0.0105, 0, Math.PI * 2, true); vert.holes.push(vh);
      const vertG = new THREE.ExtrudeGeometry(vert, { depth: 0.004, bevelEnabled: true, bevelThickness: 0.0008, bevelSize: 0.0008, bevelSegments: 1 });
      vertG.rotateY(Math.PI / 2); vertG.translate(-0.075, 0.001, 0);
      addPart(vertG);
      // Front rolled stiffening lip.
      const lipG = new THREE.BoxGeometry(0.004, 0.013, 0.086); lipG.translate(0.073, 0.0075, 0); addPart(lipG);
      // Triangular stamped side stiffening gussets at the L-bend.
      const gus = new THREE.Shape(); gus.moveTo(0, 0); gus.lineTo(0.036, 0); gus.lineTo(0, 0.034); gus.closePath();
      [-0.0415, 0.0385].forEach(function (gz) {
        const gg = new THREE.ExtrudeGeometry(gus, { depth: 0.003, bevelEnabled: false });
        gg.translate(-0.071, 0.004, gz);
        addPart(gg);
      });
      let n = 0;
      parts.forEach(function (g) { n += g.attributes.position.count; });
      const pos = new Float32Array(n * 3), nrm = new Float32Array(n * 3), uv = new Float32Array(n * 2);
      let o = 0;
      parts.forEach(function (g) {
        const c = g.attributes.position.count;
        pos.set(g.attributes.position.array, o * 3);
        nrm.set(g.attributes.normal.array, o * 3);
        if (g.attributes.uv) uv.set(g.attributes.uv.array, o * 2);
        o += c;
        g.dispose();
      });
      const out = new THREE.BufferGeometry();
      out.setAttribute("position", new THREE.BufferAttribute(pos, 3));
      out.setAttribute("normal", new THREE.BufferAttribute(nrm, 3));
      out.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
      return own(out);
    })();
    const bracketTex = K.canvasTex(128, 128, function (g, w, h) {
      g.fillStyle = "#b4bac0"; g.fillRect(0, 0, w, h);
      for (let y = 0; y < h; y++) {
        const v = 172 + Math.round(Math.sin(y * 1.9) * 8 + Math.cos(y * 4.7) * 5);
        g.fillStyle = "rgb(" + v + "," + (v + 3) + "," + (v + 6) + ")";
        g.fillRect(0, y, w, 1);
      }
    });
    const bracketMat = mat({ color: 0xffffff, map: bracketTex, bumpMap: bracketTex, bumpScale: 0.0004, metalness: 0.62, roughness: 0.46 });

    // ---------- Sequencing ----------
    let gen = 0; // bumped on every phase change and on end, so stale callbacks do nothing
    let phase = null;
    function later(sec, fn) { const g = gen; after(sec, function () { if (g === gen) fn(); }); }
    function afterLoadingScreen(fn) {
      const boot = window.EPI_BOOT;
      if (!boot || !boot.isShown()) fn(); else later(0.2, function () { afterLoadingScreen(fn); });
    }
    // Plays one line and calls done when it ends: "epiphany:voice-ended" for lines, "epiphany:thought-ended" for thoughts.
    // A line with no recording yet ends at once: it still holds its reading time (0.055 s a character, about a
    // spoken pace) before the next one, so a conversation stays readable until its clips exist.
    function play(id, done) {
      const line = STORY.LINES[id], g = gen, thought = line.kind === "p";
      const ev = thought ? "epiphany:thought-ended" : "epiphany:voice-ended";
      let startedAt = null;
      function fin(e) {
        if (thought && e && e.detail && e.detail.key !== id) return;
        window.removeEventListener(ev, fin);
        const rest = startedAt === null ? 0 : Math.max(0, line.text.length * 0.055 - (runT - startedAt));
        if (done && g === gen) { if (rest > 0.05) later(rest, done); else done(); }
      }
      window.addEventListener(ev, fin);
      // A thought waits its turn behind any line or thought until it plays; only a phase change drops it.
      (function tryPlay() {
        if (g !== gen) { window.removeEventListener(ev, fin); return; }
        const at = thought ? null : voiceAt(id);
        if (!thought) focusOn(id);
        startedAt = runT;
        const ok = K.line(id, at ? { at: at } : undefined);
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

    // After changing at the locker (or resuming at clock_in), stand at the locker stand point facing down the aisle
    // toward the locker room exit, level (pitch 0).
    function poseAfterLockerChange() {
      if (!node("plant_entrance_locker_stand")) return;
      const st = wp("plant_entrance_locker_stand");
      const ex = node("plant_entrance_locker_room_exit") ? wp("plant_entrance_locker_room_exit") : wp("plant_entrance_time_clock");
      FP().setPose({ x: st.x, z: st.z, yaw: yawTo(st, ex), pitch: 0 });
    }
    // Straight-on stand point in front of the time clock display, along the display's outward normal into the corridor.
    function clockStand(dist) {
      const disp = node("plant_entrance_time_clock_display") ? wp("plant_entrance_time_clock_display") : wp("plant_entrance_time_clock");
      const body = wp("plant_entrance_time_clock");
      let nx = disp.x - body.x, nz = disp.z - body.z;
      const nLen = Math.hypot(nx, nz);
      if (nLen > 1e-4) { nx /= nLen; nz /= nLen; }
      else {
        const sp = space && space.mount && space.mount.spawn;
        const sx = sp ? sp.x - disp.x : 0, sz = sp ? sp.z - disp.z : 1;
        const sLen = Math.hypot(sx, sz);
        if (sLen > 1e-4) { nx = sx / sLen; nz = sz / sLen; } else { nx = -1; nz = 0; }
      }
      const d = dist || 0.78;
      return { x: disp.x + nx * d, y: disp.y, z: disp.z + nz * d, disp: disp, nx: nx, nz: nz };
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
      } else if (id === "locker_room") {
        // The hallway (the flyer), then the locker room talk; the locker opens once the talk is over (tickZones).
        clockText = hhmm(ctx.getState().clockMin);
        local.talkStarted = false; local.talkDone = false; local.changing = false;
        const go = function (done) { enterSpace("plant_entrance", done); };
        if (resume) go(); else cut(go);
      } else if (id === "clock_in") {
        // Changed, in the same hallway: only the clock's time moves on (a resumed save mounts the hallway).
        clockText = hhmm(ctx.getState().clockMin);
        local.clocking = false;
        if (!resume && space && space.id === "plant_entrance") drawClock();
        else enterSpace("plant_entrance", function () {
          // A resumed save starts where the change left him: at his locker facing the aisle exit, pitch 0.
          poseAfterLockerChange();
        });
      } else if (isPress(id)) {
        // Three short runs; the cut between runs is the fade the last bracket starts (the clock jumps under it).
        local.moved = 0; local.running = true; local.carrying = false;
        if (local.tubbed === undefined) local.tubbed = 0;
        const go = function (done) { enterSpace("plant_floor", function () { atStation(); if (done) done(); }); if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_floor"); };
        if (resume) go();
        else if (id === "press") cut(go);
        else { atStation(); if (space && space.mount.setDaylight) space.mount.setDaylight(1); }
      } else if (id === "all_hands") {
        // The PA has called the floor: the crew walks to the break area; the speech starts when the player gets there.
        local.speech = false;
        if (resume) enterSpace("plant_floor", function () { atStation(); });
        else buildCrowd(space.props, true);
      } else if (id === "follow") {
        if (resume) {
          enterSpace("plant_floor", function () {
            const at = playerSpot(), S = stageAt();
            FP().setPose({ x: at.x, z: at.z, yaw: yawTo(at, S), pitch: 0 });
            local.dale.position.copy(at.clone().add(new THREE.Vector3(1.3, 0, 0.4)));
            local.followReady = true; daleToOffice();
          });
        } else { local.followReady = true; daleToOffice(); }
      } else if (id === "take_envelope") {
        const sit = function () {
          placeDaleInOffice();
          FP().sitIn(local.chairSeat, local.chairStand, { instant: !!resume, exitKeys: false });
          later(1.2, function () {
            chain(["v_pro_linda_seat", 0.4, "v_pro_linda_cut", 0.4, "v_pro_dale_work", 0.4, "p_pro_eleven", 0.4, "v_pro_linda_envelope"], function () { local.envelopeReady = true; });
          });
        };
        if (resume) enterSpace("plant_floor", function () { sit(); }); else sit();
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
          const d = wp("plant_entrance_door_floor"), sp = space.mount.spawn;
          const at = { x: d.x + (sp.x - d.x) * 0.25, z: d.z + (sp.z - d.z) * 0.25 }; // just inside the door from the floor
          // Facing up the corridor, away from the floor doors (the locker room is off it; the arrow leads there).
          FP().setPose({ x: at.x, z: at.z, yaw: yawTo(at, sp), pitch: 0 });
        });
      } else if (id === "to_car") {
        enterSpace("plant_lot", function () {
          const d = wp("plant_lot_entrance_door"), car = wp("plant_lot_car_door");
          const at = d.clone().addScaledVector(car.clone().sub(d).setY(0).normalize(), 1.6);
          FP().setPose({ x: at.x, z: at.z, yaw: yawTo(at, car), pitch: 0 });
          later(0.8, function () { play("p_pro_okay"); });
        }, { timeOfDay: "morning" });
      } else if (id === "drive") {
        runDrive(resume);
      }
    }
    function hhmm(min) { const m = Math.round(min) % 1440; return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0"); }
    function walkPerson(p, path, speed, done) {
      const pts = path.map(function (q) { return q.clone(); });
      const token = (p.userData.walkToken = (p.userData.walkToken || 0) + 1);
      let i = 0;
      p.userData.walking = true; p.userData.faceYaw = undefined;
      (function leg() {
        if (p.userData.walkToken !== token) return;
        if (i >= pts.length) { p.userData.walking = false; p.userData.dirX = 0; p.userData.dirZ = 0; stride(p, 0, 0); if (done) done(); return; }
        const from = p.position.clone(), to = pts[i++], dist = from.distanceTo(to), sec = Math.max(0.2, dist / speed);
        const hdist = Math.hypot(to.x - from.x, to.z - from.z);
        p.userData.dirX = hdist > 1e-4 ? (to.x - from.x) / hdist : 0;
        p.userData.dirZ = hdist > 1e-4 ? (to.z - from.z) / hdist : 0;
        p.rotation.y = Math.atan2(to.x - from.x, to.z - from.z);
        tween(sec, function (k) {
          if (p.userData.walkToken !== token) return;
          const ph = k * sec * 5.6;
          const ramp = Math.min(1, k * sec / 0.22, (1 - k) * sec / 0.22);
          p.position.lerpVectors(from, to, k);
          p.position.y = (0.5 - 0.5 * Math.cos(2 * ph)) * 0.032 * ramp;
          stride(p, ph, ramp);
        }, leg);
      })();
    }
    // The player's place on the line: at the station, facing the out-conveyor's end, eyes on the belt.
    function atStation() {
      const st = wp("plant_floor_station"), end = wp("plant_floor_out_conveyor");
      FP().setPose({ x: st.x, z: st.z, yaw: yawTo(st, end), pitch: -0.3 });
    }
    // After the speech Dale comes through the crowd to the player, asks him into the office, and leads the way.
    function daleComesOver() {
      const pose = FP().getPose(), me = new THREE.Vector3(pose.x, 0, pose.z);
      const dir = local.dale.position.clone().sub(me).setY(0).normalize();
      local.dalePinned = true;
      local.dale.userData.lookAt = "player";
      walkPerson(local.dale, [me.clone().addScaledVector(dir, 1.3)], 1.2, function () {
        local.dale.userData.faceYaw = yawFrom(local.dale, camPos());
        chain(["v_pro_dale_office", 0.3, "p_pro_minute"], function () { advance("all_hands"); });
      });
    }
    function daleToOffice() {
      const door = wp("plant_floor_office_door");
      local.dale.userData.lookAt = null;
      walkPerson(local.dale, [new THREE.Vector3(door.x - 1.5, 0, door.z), new THREE.Vector3(door.x, 0, door.z), officeDaleSpot()], 1.2, faceDaleAtRoger);
    }
    function officeDaleSpot() {
      const l = wp("plant_floor_linda");
      const cp = node("plant_floor_office_chair_player") ? wp("plant_floor_office_chair_player") : wp("plant_floor_office_desk");
      const toL = l.clone().sub(cp).setY(0).normalize();
      const right = new THREE.Vector3(-toL.z, 0, toL.x);
      return l.clone().addScaledVector(right, 0.68).addScaledVector(toL, 0.12).setY(0);
    }
    function faceDaleAtRoger() {
      if (!local.dale) return;
      const cp = node("plant_floor_office_chair_player") ? wp("plant_floor_office_chair_player") : wp("plant_floor_office_desk");
      const yaw = Math.atan2(cp.x - local.dale.position.x, cp.z - local.dale.position.z);
      local.dale.rotation.y = yaw;
      local.dale.userData.faceYaw = yaw;
      local.dale.userData.lookAt = "player";
      local.dalePinned = false;
    }
    function placeDaleInOffice() {
      if (!local.dale) return;
      local.dale.userData.walkToken = (local.dale.userData.walkToken || 0) + 1;
      local.dale.userData.walking = false;
      local.dale.userData.dirX = 0; local.dale.userData.dirZ = 0;
      stride(local.dale, 0, 0);
      local.dale.position.copy(officeDaleSpot());
      faceDaleAtRoger();
    }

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
    item("plant_entrance_time_clock", "Time clock", function () { return phase === "clock_in" && !local.clocking; }, function () {
      local.clocking = true;
      const cs = clockStand(0.75);
      FP().enterFocus(new THREE.Vector3(cs.x, cs.disp.y + 0.03, cs.z), cs.disp, { blendSec: 0.25, exitKeys: false });
      local.clockFocus = true;
      clockText = "IN " + hhmm(ctx.getState().clockMin); drawClock(); K.blip(1800, 1800, 0.08, 0.05, "square");
      later(0.85, function () { advance("clock_in"); });
    });
    item("plant_entrance_locker", "Locker", function () { return (phase === "locker_room" && local.talkDone && !local.changing) || (phase === "clear_locker" && !local.bagged); }, function () {
      const pv = local.lockerPivot;
      const h = local.lockerHome, o = local.lockerOpen;
      if (phase === "locker_room") {
        // Getting changed: the door opens, a fade, and he is in work clothes; the crew has gone out to the floor.
        local.changing = true;
        tween(0.5, function (k) { pv.rotation.y = h + o * ease(k); }, function () {
          fadeOut(function () {
            pv.rotation.y = h;
            const clothes = node("plant_entrance_locker_clothes"); if (clothes) clothes.visible = false; // he has them on
            Object.keys(local.people || {}).forEach(function (k) { local.people[k].visible = false; });
            poseAfterLockerChange();
            advance("locker_room");
            later(0.9, fadeIn);
          });
        });
        return;
      }
      tween(0.5, function (k) { pv.rotation.y = h + o * ease(k); }, function () {
        if (phase === "clear_locker" && !local.bagged) {
          local.bagged = true; play("p_pro_money");
          ["plant_entrance_locker_thermos", "plant_entrance_locker_photo"].forEach(function (n) { const x = node(n); if (x) x.visible = false; });
        }
        later(1.4, function () { tween(0.5, function (k) { pv.rotation.y = h + o * (1 - ease(k)); }); });
      });
    }, 2.0); // the locker bank stops the player about 1.5 m from the door
    item("plant_floor_out_conveyor", "Bracket", function () { return isPress(phase) && local.running && !local.carrying && local.moved < PRESS_RUNS[phase]; }, function () {
      local.carrying = true;
      const b = local.conveyor[local.conveyor.length - 1], t = local.tubPos, n = local.tubbed % 12;
      const from = b.position.clone(), to = new THREE.Vector3(t.x - 0.2 + (n % 3) * 0.18, 0.12 + Math.floor(n / 3) * 0.05, t.z - 0.1 + (n % 2) * 0.2);
      tween(0.7, function (k) { const e = ease(k); b.position.lerpVectors(from, to, e); b.position.y += Math.sin(k * Math.PI) * 0.35; b.rotation.z = e * 1.4; }, function () {
        local.conveyor.pop();
        const nb = mesh(bracketGeo.clone(), bracketMat, space.props); nb.position.copy(local.conveyor[0].position).addScaledVector(local.convDir, -0.42); local.conveyor.unshift(nb);
        local.moved++; local.tubbed++; local.carrying = false; K.burst(0.05, 0.12, "bandpass", 2400, 4);
        if (phase === "press" && local.moved === 4) play("p_pro_rhythm");
        if (local.moved === PRESS_RUNS[phase]) {
          const id = phase;
          if (id === "press_3") lineStops();
          else { local.running = false; fadeOut(function () { advance(id); later(1.0, fadeIn); }); }
        }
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
      if (phase === "locker_room" && space.id === "plant_entrance" && !local.saidFlyer && runT - space.at > 2 && looksAt(local.flyer, 2.5, 0.45)) {
        local.saidFlyer = true;
        // The close-up (PR20) holds through both lines, then hands the view back.
        startShot(local.flyer);
        later(0.5, function () { play("p_pro_flyer", function () { later(0.6, function () { play("p_pro_nothing", function () { later(0.5, endShot); }); }); }); });
      }
      // The locker room talk starts as the player comes up to its door (after the flyer close-up, if that is running).
      if (phase === "locker_room" && space.id === "plant_entrance" && !local.talkStarted && !shot && runT - space.at > 2 && local.people && local.people.stan) {
        // Just short of the room's zone (just inside its door), so the player walks in on it; the old room: its door.
        const z = node("plant_entrance_locker_room_zone"), d = wp(z ? "plant_entrance_locker_room_zone" : "plant_entrance_locker_room_door"), p = FP().getPose();
        const c = local.talkCenter, inRoom = c && Math.hypot(p.x - c.x, p.z - c.z) < 5.5;
        if (inRoom || Math.hypot(p.x - d.x, p.z - d.z) < (z ? (z.userData.radius || 1.2) + 1.5 : 2.6)) { local.talkStarted = true; startLockerTalk(); }
      }
      if (phase === "all_hands" && space.id === "plant_floor" && !local.speech && local.stage) {
        const p = FP().getPose();
        const zn = node("plant_floor_allhands_zone");
        // In the gather zone, or anywhere within the crowd's reach of the manager (7.5 m).
        if ((zn && near("plant_floor_allhands_zone", (zn.userData.radius || 2.5) + 0.5)) || Math.hypot(p.x - local.stage.x, p.z - local.stage.z) < 7.5) { local.speech = true; startSpeech(); }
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
    const tempLampTex = K.canvasTex(256, 128, function (g, w, h) {
      // Glowing red backlit coolant temperature warning telltale (ISO thermometer + waves + TEMP label).
      g.fillStyle = "#3a0404"; g.fillRect(0, 0, w, h);
      const grad = g.createRadialGradient(w * 0.5, h * 0.45, 10, w * 0.5, h * 0.5, w * 0.56);
      grad.addColorStop(0, "#ff2a18"); grad.addColorStop(0.65, "#c80c06"); grad.addColorStop(1, "#5c0402");
      g.fillStyle = grad; g.fillRect(6, 6, w - 12, h - 12);
      g.strokeStyle = "#ff8578"; g.lineWidth = 3; g.strokeRect(8, 8, w - 16, h - 16);
      // Thermometer stem and bulb.
      g.fillStyle = "#fff5f0"; g.strokeStyle = "#fff5f0"; g.lineCap = "round"; g.lineWidth = 6;
      g.beginPath(); g.moveTo(80, 22); g.lineTo(80, 68); g.stroke();
      g.beginPath(); g.arc(80, 74, 10, 0, Math.PI * 2); g.fill();
      // Tick marks on thermometer stem.
      g.lineWidth = 4;
      [30, 42, 54].forEach(function (ty) { g.beginPath(); g.moveTo(86, ty); g.lineTo(100, ty); g.stroke(); });
      // Coolant waves around thermometer bulb.
      g.lineWidth = 4.5;
      [78, 94].forEach(function (wy) {
        g.beginPath();
        for (let x = 42; x <= 118; x += 4) {
          const y = wy + Math.sin((x - 42) * 0.22) * 4.5;
          if (x === 42) g.moveTo(x, y); else g.lineTo(x, y);
        }
        g.stroke();
      });
      // Crisp TEMP label on the right half of the telltale window.
      g.fillStyle = "#fff5f0"; g.font = "bold 38px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
      g.fillText("TEMP", 180, 66);
    });
    function runDrive(resume) {
      drive = { t: 0, v: CRUISE, s: 0, temp: 0.5, ready: false };
      enterSpace("plant_lot", function () {
        const seat = node("car_seat_eye_fl"), stand = node("car_stand_fl");
        let car = seat; while (car && car.parent && car.parent !== space.mount.root) car = car.parent;
        const path = [];
        for (let i = 0; node("plant_road_path_" + i); i++) path.push(wp("plant_road_path_" + i));
        if (!seat || !stand || !car || path.length < 2) { console.error("[prologue] the drive needs the car seat and the road path"); later(1, function () { advance("drive"); }); return; }
        const end = path[path.length - 1], dir = end.clone().sub(path[0]).setY(0).normalize();
        const stopAt = end.clone().addScaledVector(dir, -DRIVE_STOP_BACK);
        const dist = CRUISE * CRUISE_SEC + CRUISE * BRAKE_SEC / 2;
        drive.car = car; drive.dist = dist; drive.from = stopAt.clone().addScaledVector(dir, -dist); drive.dir = dir; drive.baseY = car.position.y;
        // The car's nose is its -z: turn it down the road, parented in the plant's (unrotated) frame.
        car.rotation.set(0, Math.atan2(-dir.x, -dir.z), 0);
        placeCar(0);
        drive.needles = {};
        Object.keys(GAUGES).forEach(function (k) { drive.needles[k] = node("car_gauge_" + k + "_needle"); });
        // Mount the glowing red overheat warning lamp directly on the instrument cluster plane beside the temp gauge.
        // Kept opaque (not transparent) so it renders crisply behind the transmissive cluster lens glass.
        const tempHost = drive.needles.temp && drive.needles.temp.parent;
        if (tempHost) {
          const lampMat = own(new THREE.MeshBasicMaterial({ map: tempLampTex, toneMapped: false, side: THREE.DoubleSide }));
          const lamp = new THREE.Mesh(own(new THREE.PlaneGeometry(0.026, 0.014)), lampMat);
          lamp.name = "prologue_dash_temp_lamp";
          lamp.position.set(-0.044, 0.012, 0.006);
          lamp.visible = false;
          tempHost.add(lamp);
          drive.tempLamp = lamp;
          const lampLight = new THREE.PointLight(0xff1e10, 0, 0.22, 2);
          lampLight.position.set(-0.044, 0.012, 0.024);
          tempHost.add(lampLight);
          drive.tempLampLight = lampLight;
        }
        car.traverse(function (o) { if (o.isMesh) (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) { if (/gw_int_gauge_(print|needle)/.test(m.name || "") && m.emissive) m.emissiveIntensity = 1; }); });
        // sitIn needs open floor at the standing spot: a strip along the road stands in for the lot's walk map.
        const sp = wp("car_stand_fl"), RC = window.EPIPHANY_FP.roomCollision;
        FP().setSpace({ collision: RC(Math.min(sp.x, end.x) - 4, sp.z - 4, Math.max(sp.x, end.x) + 4, sp.z + 4), spawn: { x: sp.x, z: sp.z, yaw: 0, pitch: 0 } });
        if (!FP().sitIn(seat, stand, { instant: true, exitKeys: false, follow: true })) console.error("[prologue] could not seat the player for the drive");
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
      d.s = Math.min(d.dist, d.s + d.v * dt);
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
      const hot = d.temp >= 0.85 || d.t >= 15;
      if (d.tempLamp) {
        d.tempLamp.visible = hot;
        if (hot) {
          const pulse = 0.88 + 0.12 * Math.sin(d.t * 7);
          d.tempLamp.material.color.setRGB(pulse, pulse, pulse);
        }
      }
      if (d.tempLampLight) d.tempLampLight.intensity = hot ? 0.05 : 0;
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
      tickPeople(dt);
      if (space && space.id === "plant_floor" && local.conveyor) {
        const speed = local.running ? 1 : Math.max(0, 1 - (local.winding || 0));
        const andon = local.running ? "green" : speed < 0.05 ? "red" : "yellow";
        if (local.andonCtl) {
          if (andon !== local.andonState) { local.andonState = andon; local.andonCtl.setAndon(andon); }
          const running = speed > 0.05;
          if (running !== local.lineState && local.andonCtl.setLineRunning) { local.lineState = running; local.andonCtl.setLineRunning(running); }
        } else if (local.andon) {
          local.andon[0].material.emissiveIntensity = andon === "green" ? 2.2 : 0.05;
          local.andon[1].material.emissiveIntensity = andon === "red" ? 1.6 + Math.sin(elapsed * 6) * 0.6 : 0.05;
        }
        if (isPress(phase) && local.running && !local.carrying) {
          const lead = local.conveyor[local.conveyor.length - 1];
          if (lead.position.clone().sub(local.convEnd).dot(local.convDir) < -0.16) local.conveyor.forEach(function (b) { b.position.addScaledVector(local.convDir, dt * 0.18 * speed); });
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
        ready: { follow: !!local.followReady, envelope: !!local.envelopeReady, badge: !!local.badgeReady, bagged: !!local.bagged, talk: !!local.talkDone, speech: !!local.speech },
        people: people.map(function (g) { return g.userData.who + (g.userData.body ? "" : ":stub"); }),
        pose: pose ? { x: Math.round(pose.x * 100) / 100, z: Math.round(pose.z * 100) / 100 } : null, drive: drive ? Math.round(drive.t * 10) / 10 : null, shot: shot ? { k: Math.round(shot.k * 100) / 100, dir: shot.dir, fov: Math.round(K.camera.fov * 10) / 10 } : null };
    };
    // The anchor or zone the current step waits on, so a scripted run can say where it got stuck.
    function waitingFor() {
      switch (phase) {
        case "lot": return FP() && FP().isFocused() ? "stand up" : "plant_lot_entrance_door";
        case "locker_room": return !local.talkStarted ? "plant_entrance_locker_room_door" : !local.talkDone ? "the locker room talk" : "plant_entrance_locker";
        case "clock_in": return "plant_entrance_time_clock";
        case "press": case "press_2": case "press_3": return local.running ? "plant_floor_out_conveyor" : "the PA";
        case "all_hands": return local.speech ? "the all-hands" : "the break area";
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
        if (name === "plant_entrance_time_clock" || name === "plant_entrance_time_clock_display") {
          const cs = clockStand(0.8);
          if (FP().setPose({ x: cs.x, z: cs.z, yaw: yawTo(cs, cs.disp), pitch: 0 })) {
            const p = FP().getPose();
            FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(cs.disp.x - p.eyeX), -(cs.disp.z - p.eyeZ)), pitch: Math.atan2(cs.disp.y - p.eyeY, Math.hypot(cs.disp.x - p.eyeX, cs.disp.z - p.eyeZ)) });
            return "ok";
          }
        }
        if (name === "plant_entrance_locker" && node("plant_entrance_locker_stand")) {
          const st = wp("plant_entrance_locker_stand"), lk = wp("plant_entrance_locker");
          const ty = lk.y < 0.35 ? 1.45 : lk.y;
          if (FP().setPose({ x: st.x, z: st.z, yaw: yawTo(st, lk), pitch: 0 })) {
            const p = FP().getPose();
            FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(lk.x - p.eyeX), -(lk.z - p.eyeZ)), pitch: Math.atan2(ty - p.eyeY, Math.hypot(lk.x - p.eyeX, lk.z - p.eyeZ)) });
            return "ok";
          }
        }
        const v = wp(name);
        const ty = v.y < 0.35 ? 1.35 : v.y;
        for (let r = 0.35; r <= 1.6; r += 0.1) for (let i = 0; i < 24; i++) {
          const a = i / 24 * Math.PI * 2, x = v.x + Math.cos(a) * r, z = v.z + Math.sin(a) * r;
          if (FP().setPose({ x: x, z: z, yaw: Math.atan2(-(v.x - x), -(v.z - z)), pitch: 0 })) {
            const p = FP().getPose();
            FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(v.x - p.eyeX), -(v.z - p.eyeZ)), pitch: Math.atan2(ty - p.eyeY, Math.hypot(v.x - p.eyeX, v.z - p.eyeZ)) });
            return "ok";
          }
        }
        return "blocked";
      },
      // Straight-on stand point for props that have one (used by proofs).
      standPoint: function (name) {
        if (name === "plant_entrance_time_clock" || name === "plant_entrance_time_clock_display") {
          const cs = clockStand(0.8);
          return { x: cs.x, y: cs.y, z: cs.z };
        }
        if (name === "plant_entrance_locker" && node("plant_entrance_locker_stand")) {
          const st = wp("plant_entrance_locker_stand");
          return { x: st.x, y: st.y, z: st.z };
        }
        return null;
      },
      // Turns the player toward a node, as the player's own look would.
      lookAt: function (name) { const v = wp(name), ty = v.y < 0.35 ? 1.35 : v.y, p = FP().getPose(); FP().setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(v.x - p.eyeX), -(v.z - p.eyeZ)), pitch: Math.atan2(ty - p.eyeY, Math.hypot(v.x - p.eyeX, v.z - p.eyeZ)) }); return "ok"; }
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
      else if (phase === "locker_room") {
        // The room's door until the talk starts; nothing while it runs (the player stands and listens); then the locker.
        if (!local.talkStarted) {
          const door = node("plant_entrance_men_locker_door");
          obj = door && meshUnder(door) ? door : node("plant_entrance_locker_room_zone") ? marker("plant_entrance_locker_room_zone", 1.0, 2.1, 0.2) : marker("plant_entrance_locker_room_door", 1.0, 2.1, 0.2);
          place = "Locker room";
        }
        else if (local.talkDone && !local.changing) { obj = marker("plant_entrance_locker", 0.7, 1.8, 0.7); place = "Your locker"; }
      }
      else if (phase === "clock_in") { obj = marker("plant_entrance_time_clock", 0.4, 0.5, 0.4); place = "Time clock"; }
      else if (isPress(phase) && local.running && local.moved < PRESS_RUNS[phase] && local.conveyor) { obj = local.conveyor[local.conveyor.length - 1]; place = "Press"; }
      else if (phase === "all_hands" && !local.speech && local.pallet) { obj = local.people.glen || local.pallet; place = "All-hands"; }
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
    // True whenever the keycap controls card must stay hidden (any prologue phase past the initial lot walk, or any
    // active dialog, talk, speech, change fade, or scripted close-up shot).
    const blocksControlsCard = function () {
      return !alive || phase !== "lot" || !!shot || !!local.changing || !!local.talkStarted || !!local.speech;
    };
    return { update: update, dispose: dispose, view: view, ownsView: ownsView, wayTarget: wayTarget, cameraOverride: cameraOverride, focusDistance: focusDistance, inShot: function () { return !!shot; }, blocksControlsCard: blocksControlsCard, isAlive: function () { return alive; } };
  }

  window.EPIPHANY_PROLOGUE = { create: create };
})();
