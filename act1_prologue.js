/* Epiphany prologue, "Friday": the layoff at Halvorsen Stamping, played before the discovery (ACT1_STORY.md
 * section 14). Runs on the discovery runtime's kit. The plant, the lot and the drive are stand-in box rooms
 * 60 m east of the garage until epi-plant's spaces land; the player moves between fixed spots ("walk spots")
 * until epi-controls can walk outside the garage. Off unless the sim's prologue switch is on.
 */
(function () {
  "use strict";
  if (!window.EPIPHANY_ACT1) return;

  // Stand-in layout, in meters, relative to the rooms' origin. The lot faces the plant along -z.
  const ORIGIN = [60, 0, 0];
  const DRIVE = [120, 0, 0]; // the drive rig sits apart, so the lot is never in view behind it
  const SPOTS = {
    seat: { pos: [-0.35, 1.12, 0.25], look: [-0.35, 1.05, -6], walk: true, reach: 3, lookRange: [1.2, 0.5], blend: 1.2 },
    byCar: { pos: [1.3, 1.66, 0.4], look: [0, 1.6, -18], walk: true, reach: 30, lookRange: [1.4, 0.5], blend: 1.6 },
    // Waypoints, so a walk goes through doorways instead of walls.
    doorOut: { pos: [0, 1.66, -16.6], look: [0, 1.5, -26], walk: true, blend: 3.4 },
    doorIn: { pos: [0, 1.66, -19.4], look: [-2, 1.5, -21], walk: true, blend: 1.3 },
    floorMid: { pos: [2.6, 1.66, -38.2], look: [-6, 1.4, -41], walk: true, blend: 2.4 },
    clock: { pos: [-2.7, 1.66, -20.8], look: [-3.95, 1.45, -21.1], walk: true, reach: 3, lookRange: [1.4, 0.5], blend: 5 },
    work: { pos: [3.0, 1.66, -32.6], look: [2.2, 1.05, -34.6], walk: true, reach: 3, lookRange: [1.6, 0.6], blend: 5 },
    officeDoor: { pos: [-5.3, 1.66, -41.0], look: [-8, 1.3, -43.5], walk: true, reach: 4, lookRange: [1.2, 0.5], blend: 5 },
    chair: { pos: [-8.0, 1.2, -42.1], look: [-8.0, 1.3, -44.2], walk: true, reach: 2.5, lookRange: [0.9, 0.5], blend: 2.5 },
    aisle: { pos: [0.0, 1.66, -29.5], look: [3.3, 1.2, -21.6], walk: true, reach: 12, lookRange: [1.4, 0.5], blend: 5.5 },
    locker: { pos: [2.5, 1.66, -21.6], look: [3.6, 1.3, -21.6], walk: true, reach: 8, lookRange: [1.4, 0.5], blend: 6 },
    passClock: { pos: [0.2, 1.66, -19.6], look: [-3.9, 1.45, -20.6], walk: true, reach: 3, lookRange: [1, 0.4], blend: 2.6 },
    outside: { pos: [0.2, 1.66, -16.3], look: [0, 1.0, 0], walk: true, reach: 25, lookRange: [1.4, 0.5], blend: 2.2 },
    drive: { pos: [-0.35, 1.12, 0.25], look: [-0.35, 1.0, -8], walk: true, reach: 0.1, lookRange: [0.9, 0.4], blend: 0.01 }
  };
  const PRESS_N = 6;

  window.EPIPHANY_ACT1.addStage(function (K) {
    const THREE = K.THREE, ctx = K.ctx, SIM = K.SIM, mesh = K.mesh, mat = K.mat, after = K.after, tween = K.tween, ease = K.ease;
    const STORY = window.EPIPHANY_ACT1_STORY;
    const root = new THREE.Group(); root.name = "prologue_standin"; root.visible = false;
    root.position.set(ORIGIN[0], ORIGIN[1], ORIGIN[2]);
    const rig = new THREE.Group(); rig.name = "prologue_drive"; rig.visible = false;
    rig.position.set(DRIVE[0], DRIVE[1], DRIVE[2]);
    K.scene.add(root); K.scene.add(rig);
    const box = function (w, h, d, color, x, y, z, parent, opts) {
      const mt = mat(Object.assign({ color: color, roughness: 0.85 }, opts || {})); mt.name = "act1_prologue";
      const m = mesh(new THREE.BoxGeometry(w, h, d), mt, parent || root);
      m.position.set(x, y, z); return m;
    };
    // Spots in world space: the same table, offset to the rooms (or the drive rig).
    const spot = {};
    Object.keys(SPOTS).forEach(function (k) {
      const o = k === "drive" ? DRIVE : ORIGIN, d = SPOTS[k];
      spot[k] = Object.assign({}, d, { pos: [d.pos[0] + o[0], d.pos[1], d.pos[2] + o[2]], look: [d.look[0] + o[0], d.look[1], d.look[2] + o[2]] });
    });

    // ---------- The lot at 5:41 AM ----------
    box(34, 0.02, 30, 0x2b2c2e, 0, -0.01, -4);
    for (let i = -4; i <= 4; i++) box(0.1, 0.005, 4.6, 0xc9c4b0, i * 2.6 + 1.3, 0.005, 0.2);
    const carBody = new THREE.Group(); root.add(carBody);
    const paint = { color: 0x5a1d1a, roughness: 0.4, metalness: 0.5 };
    const shell = [box(1.8, 0.62, 4.4, paint.color, 0, 0.55, 0, carBody, paint), box(1.6, 0.5, 2.1, paint.color, 0, 1.11, 0.25, carBody, paint),
      box(1.5, 0.42, 0.04, 0x1d2630, 0, 1.12, -0.83, carBody, { roughness: 0.1, metalness: 0.2 })];
    const carDoor = box(0.05, 0.9, 1.1, paint.color, -0.92, 0.72, 0.2, carBody, paint);
    [[0.2, 0.92], [3.8, -1.6], [-6.2, 5.0], [8.8, -2.3]].forEach(function (p, i) { // other shifts' cars
      const c = [0x39434d, 0x6b6e70, 0x24303a, 0x7a6a4e][i];
      if (i === 0) return;
      box(1.8, 0.62, 4.4, c, p[0] * 2, 0.55, p[1], root, { roughness: 0.5, metalness: 0.4 });
      box(1.6, 0.5, 2.1, c, p[0] * 2, 1.11, p[1] + 0.25, root, { roughness: 0.5, metalness: 0.4 });
    });
    // Plant facade, the staff door and its lamp; sodium lamps over the lot.
    box(44, 9, 0.4, 0x6f6a62, 0, 4.5, -18.2);
    const sign = mesh(new THREE.PlaneGeometry(9, 1.1), new THREE.MeshBasicMaterial({ map: K.canvasTex(1024, 128, function (g, w, h) {
      g.fillStyle = "#1c2a3a"; g.fillRect(0, 0, w, h); g.fillStyle = "#e9e4d6"; g.font = "bold 76px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
      g.fillText("HALVORSEN STAMPING", w / 2, h / 2 + 4);
    }) }), root);
    sign.position.set(0, 6.8, -17.98);
    const staffDoor = box(1.1, 2.15, 0.08, 0x3d4b57, 0, 1.08, -17.97, root, { metalness: 0.5, roughness: 0.5 });
    const doorLamp = new THREE.PointLight(0xffe2b0, 6, 9, 2); doorLamp.position.set(0, 2.8, -17.4); root.add(doorLamp);
    [[-7, -6], [7, -6], [-7, 4], [7, 4]].forEach(function (p) {
      box(0.14, 6, 0.14, 0x4a4b4d, p[0], 3, p[1]);
      const l = new THREE.PointLight(0xffb066, 22, 16, 2); l.position.set(p[0], 5.8, p[1]); root.add(l);
    });
    root.add(new THREE.HemisphereLight(0x2a3550, 0x141210, 0.6));

    // ---------- Inside: the entrance (time clock, flyer, lockers) and the press floor ----------
    box(8, 0.02, 8, 0x8a8478, 0, 0, -22);
    box(0.2, 3.4, 8, 0xb6b0a2, -4, 1.7, -22); box(0.2, 3.4, 8, 0xb6b0a2, 4, 1.7, -22);
    box(8, 0.2, 8, 0x8f8a80, 0, 3.4, -22);
    box(2.8, 3.4, 0.2, 0xb6b0a2, -2.6, 1.7, -26); box(2.8, 3.4, 0.2, 0xb6b0a2, 2.6, 1.7, -26);
    const ceilA = new THREE.PointLight(0xf2f4ff, 9, 10, 2); ceilA.position.set(0, 3.1, -21); root.add(ceilA);
    let clockText = "05:41";
    const clockTex = K.canvasTex(256, 96, function () {});
    function drawClock() {
      const g = clockTex.image.getContext("2d");
      g.fillStyle = "#0b1410"; g.fillRect(0, 0, 256, 96); g.fillStyle = "#7dff9a"; g.font = "bold 44px monospace"; g.textAlign = "center"; g.textBaseline = "middle";
      g.fillText(clockText, 128, 50); clockTex.needsUpdate = true;
    }
    drawClock();
    const timeClock = box(0.12, 0.42, 0.32, 0x30343a, -3.86, 1.35, -20.8, root, { metalness: 0.4, roughness: 0.5 });
    const clockFace = mesh(new THREE.PlaneGeometry(0.24, 0.09), new THREE.MeshBasicMaterial({ map: clockTex }), root);
    clockFace.position.set(-3.795, 1.45, -20.8); clockFace.rotation.y = Math.PI / 2;
    const board = box(0.04, 0.9, 1.3, 0x8a6a45, -3.88, 1.5, -22.3);
    const flyer = mesh(new THREE.PlaneGeometry(0.3, 0.4), mat({ map: K.canvasTex(256, 340, function (g, w, h) {
      g.fillStyle = "#f4f1e6"; g.fillRect(0, 0, w, h); g.fillStyle = "#222"; g.textAlign = "center";
      g.font = "bold 28px sans-serif"; g.fillText("ALL-HANDS", w / 2, 60); g.fillText("MEETING", w / 2, 94);
      g.font = "20px sans-serif"; g.fillText("Friday, 2:00 PM", w / 2, 150); g.fillText("Break room", w / 2, 180);
      g.font = "16px sans-serif"; g.fillText("Attendance required", w / 2, 250); g.fillText("Management", w / 2, 300);
    }), roughness: 0.9 }), root);
    flyer.position.set(-3.855, 1.55, -22.05); flyer.rotation.y = Math.PI / 2;
    const lockers = [];
    for (let i = 0; i < 5; i++) {
      box(0.5, 1.9, 0.48, 0x55657a, 3.62, 0.95, -20.2 - i * 0.5, root, { metalness: 0.6, roughness: 0.45 });
      const pivot = new THREE.Group(); pivot.position.set(3.37, 0.95, -19.96 - i * 0.5); root.add(pivot);
      const d = box(0.03, 1.84, 0.47, 0x60728a, 0, 0, -0.235, pivot, { metalness: 0.6, roughness: 0.4 }); d.userData.pivot = pivot;
      lockers.push(d);
    }
    const myLocker = lockers[2];
    const thermos = box(0.08, 0.26, 0.08, 0x2f6b4c, 3.62, 1.3, -21.25, root, { metalness: 0.6, roughness: 0.35 });
    const photo = box(0.02, 0.13, 0.18, 0xd9cfb4, 3.84, 1.5, -21.0);
    const bag = box(0.3, 0.32, 0.14, 0xc8b48a, 3.45, 0.9, -21.0); bag.visible = false;

    box(26, 0.02, 26, 0x77736b, 0, 0, -39);
    box(26, 0.2, 26, 0x55524c, 0, 7.5, -39);
    box(0.3, 7.5, 26, 0x8c877d, -13, 3.75, -39); box(0.3, 7.5, 26, 0x8c877d, 13, 3.75, -39); box(26, 7.5, 0.3, 0x8c877d, 0, 3.75, -52);
    box(26, 4.1, 0.3, 0x8c877d, 0, 5.45, -26);
    box(0.6, 0.01, 22, 0xd6b43a, 1.8, 0.012, -39); // the yellow walkway line
    const floorLights = [];
    [[-6, -31], [6, -31], [-6, -45], [6, -45], [0, -38]].forEach(function (p) {
      const l = new THREE.PointLight(0xf0f2ff, 24, 18, 2); l.position.set(p[0], 7.0, p[1]); root.add(l); floorLights.push(l);
    });
    // Line four: three presses, the out-conveyor and the tub; an andon tower on the last press.
    const rams = [];
    [-6, 0, 6].forEach(function (x) {
      box(0.5, 4.6, 0.5, 0x3a5a7a, x - 1.0, 2.3, -34.6, root, { metalness: 0.5, roughness: 0.5 });
      box(0.5, 4.6, 0.5, 0x3a5a7a, x + 1.0, 2.3, -34.6, root, { metalness: 0.5, roughness: 0.5 });
      box(2.6, 0.8, 1.4, 0x3a5a7a, x, 4.9, -34.6, root, { metalness: 0.5, roughness: 0.5 });
      box(2.2, 0.9, 1.4, 0x2d3036, x, 0.45, -34.6, root, { metalness: 0.6, roughness: 0.5 });
      rams.push(box(1.5, 0.7, 1.0, 0x6a6e74, x, 3.0, -34.6, root, { metalness: 0.7, roughness: 0.35 }));
    });
    box(2.2, 0.1, 0.7, 0x2a2b2e, 2.4, 0.86, -34.4, root, { roughness: 0.6 });
    box(2.2, 0.8, 0.05, 0x3c3e42, 2.4, 0.42, -34.05); box(2.2, 0.8, 0.05, 0x3c3e42, 2.4, 0.42, -34.75);
    const tub = new THREE.Group(); tub.position.set(4.1, 0, -34.4); root.add(tub);
    box(1.1, 0.06, 1.0, 0x4d5a3e, 0, 0.03, 0, tub); box(1.1, 0.7, 0.06, 0x4d5a3e, 0, 0.35, 0.5, tub); box(1.1, 0.7, 0.06, 0x4d5a3e, 0, 0.35, -0.5, tub);
    box(0.06, 0.7, 1.0, 0x4d5a3e, 0.55, 0.35, 0, tub); box(0.06, 0.7, 1.0, 0x4d5a3e, -0.55, 0.35, 0, tub);
    const andon = [0x2ecc55, 0xe0a020, 0xd03028].map(function (c, i) {
      const m = mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.16, 16), new THREE.MeshStandardMaterial({ color: c, emissive: c, emissiveIntensity: i === 0 ? 2.2 : 0.05 }), root);
      m.position.set(7.0, 5.45 + i * 0.17, -34.0); return m;
    });
    const bracketGeo = (function () { const s = new THREE.Shape(); s.moveTo(0, 0); s.lineTo(0.22, 0); s.lineTo(0.22, 0.03); s.lineTo(0.03, 0.03); s.lineTo(0.03, 0.14); s.lineTo(0, 0.14); s.closePath(); return new THREE.ExtrudeGeometry(s, { depth: 0.09, bevelEnabled: false }); })();
    const bracketMat = mat({ color: 0x9aa0a6, metalness: 0.85, roughness: 0.35 });
    const conveyor = [];
    for (let i = 0; i < 5; i++) { const b = mesh(bracketGeo.clone(), bracketMat, root); b.position.set(1.5 + i * 0.4, 0.91, -34.45); conveyor.push(b); }
    const tubPile = [];
    const conveyorEnd = box(0.6, 0.3, 0.7, 0x000000, 2.95, 1.0, -34.4); conveyorEnd.material.visible = false;
    // The office: glass walls, the desk, the chair; Linda behind the desk, Dale on the floor until he comes over.
    const glass = mat({ color: 0x9fb4c0, roughness: 0.05, metalness: 0.1, transparent: true, opacity: 0.22 });
    [[-8, -39.0, 4, 0.06], [-8, -45.0, 4, 0.06]].forEach(function (w) { mesh(new THREE.BoxGeometry(w[2], 2.6, w[3]), glass, root).position.set(w[0], 1.3, w[1]); });
    mesh(new THREE.BoxGeometry(0.06, 2.6, 1.4), glass, root).position.set(-6.0, 1.3, -39.7);
    mesh(new THREE.BoxGeometry(0.06, 2.6, 3.4), glass, root).position.set(-6.0, 1.3, -43.3);
    box(4, 0.1, 6, 0xd8d6cf, -8, 2.65, -42);
    const officeLight = new THREE.PointLight(0xfff4e0, 5, 6, 2); officeLight.position.set(-8, 2.4, -42.5); root.add(officeLight);
    box(1.6, 0.05, 0.8, 0x6b4a2e, -8, 0.75, -43.2); box(1.5, 0.72, 0.05, 0x5a3e27, -8, 0.37, -43.55);
    box(0.5, 0.06, 0.5, 0x2a2a2e, -8, 0.46, -42.2); box(0.5, 0.5, 0.06, 0x2a2a2e, -8, 0.72, -41.95);
    function person(shirt, h) {
      const g = new THREE.Group(); root.add(g);
      mesh(new THREE.CapsuleGeometry(0.2, h - 0.75, 6, 12), mat({ color: shirt, roughness: 0.8 }), g).position.y = (h - 0.3) / 2;
      mesh(new THREE.SphereGeometry(0.115, 16, 12), mat({ color: 0xc89a7a, roughness: 0.7 }), g).position.y = h - 0.13;
      return g;
    }
    const linda = person(0x5a2a3a, 1.68); linda.position.set(-8, 0, -44.1);
    const dale = person(0x243a5a, 1.82); dale.position.set(-6.8, 0, -41.0);
    const envelope = box(0.24, 0.006, 0.11, 0xd9c79c, -7.85, 0.78, -42.95);
    const badgeHeld = box(0.054, 0.086, 0.004, 0xe8e8ea, -7.9, 0.98, -42.38); // held up in front of the chair
    badgeHeld.rotation.x = -0.5; badgeHeld.visible = false;
    const badgeDesk = box(0.054, 0.004, 0.086, 0xe8e8ea, -8.2, 0.78, -42.9); badgeDesk.visible = false;
    const deskHit = box(1.6, 0.2, 0.8, 0x000000, -8, 0.82, -43.2); deskHit.material.visible = false;

    // ---------- The drive: the car interior on a scrolling road ----------
    box(10, 0.02, 400, 0x232426, 0, -0.01, -150, rig);
    const dashes = [];
    for (let i = 0; i < 24; i++) dashes.push(box(0.14, 0.006, 3, 0xd8d2b8, 0, 0.004, -i * 9, rig));
    const posts = [];
    for (let i = 0; i < 10; i++) {
      const p = new THREE.Group(); rig.add(p); p.position.set(i % 2 ? 6 : -6, 0, -i * 22);
      box(0.16, 6, 0.16, 0x4a4b4d, 0, 3, 0, p); box(1.2, 0.12, 0.3, 0x4a4b4d, i % 2 ? -0.6 : 0.6, 6, 0, p);
      posts.push(p);
    }
    const blocks = [];
    for (let i = 0; i < 12; i++) { const b = box(6, 4 + (i * 37 % 5), 8, [0x4a4640, 0x3d4248, 0x55504a][i % 3], (i % 2 ? 1 : -1) * (11 + i % 3), 2.5, -i * 18, rig); blocks.push(b); }
    const signal = new THREE.Group(); rig.add(signal);
    box(0.18, 5.4, 0.18, 0x3a3b3d, 4.6, 2.7, 0, signal); box(4.4, 0.16, 0.16, 0x3a3b3d, 2.4, 5.3, 0, signal);
    box(0.36, 1.0, 0.3, 0x1c1d1f, 0.6, 4.7, 0, signal);
    const red = mesh(new THREE.SphereGeometry(0.1, 16, 12), new THREE.MeshStandardMaterial({ color: 0xff2a1a, emissive: 0xff2a1a, emissiveIntensity: 3 }), signal); red.position.set(0.6, 5.0, 0.16);
    const redGlow = new THREE.PointLight(0xff3020, 3, 12, 2); redGlow.position.set(0.6, 5.0, 0.6); signal.add(redGlow);
    // The driver's view: dash, hood, pillars, roof, wheel and the temperature gauge. Built for the lot car and the drive.
    const gaugeTex = K.canvasTex(128, 128, function (g) {
      g.fillStyle = "#0c0c0c"; g.beginPath(); g.arc(64, 64, 62, 0, Math.PI * 2); g.fill();
      g.strokeStyle = "#ddd"; g.lineWidth = 3; g.beginPath(); g.arc(64, 64, 48, Math.PI * 0.8, Math.PI * 2.2); g.stroke();
      g.strokeStyle = "#e0301e"; g.lineWidth = 6; g.beginPath(); g.arc(64, 64, 48, Math.PI * 1.95, Math.PI * 2.2); g.stroke();
      g.fillStyle = "#ddd"; g.font = "bold 18px sans-serif"; g.textAlign = "center"; g.fillText("C", 28, 100); g.fillText("H", 100, 100);
    });
    function buildCab(parent) {
      const c = new THREE.Group(); parent.add(c);
      box(1.7, 0.3, 0.5, 0x1e1d1c, 0, 0.82, -0.6, c, { roughness: 0.7 });
      box(1.8, 0.1, 1.6, paint.color, 0, 0.72, -1.7, c, paint); // the hood
      box(0.06, 0.62, 0.06, 0x1e1d1c, -0.82, 1.24, -0.75, c); box(0.06, 0.62, 0.06, 0x1e1d1c, 0.82, 1.24, -0.75, c);
      box(1.7, 0.08, 1.4, 0x2a2826, 0, 1.56, 0.0, c);
      const wh = mesh(new THREE.TorusGeometry(0.18, 0.02, 8, 28), mat({ color: 0x151515, roughness: 0.6 }), c);
      wh.position.set(-0.35, 0.98, -0.38); wh.rotation.x = -1.15;
      const gg = mesh(new THREE.CircleGeometry(0.045, 32), new THREE.MeshBasicMaterial({ map: gaugeTex }), c);
      gg.position.set(-0.22, 1.0, -0.36); gg.rotation.x = -0.55;
      const nd = mesh(new THREE.BoxGeometry(0.003, 0.036, 0.002), new THREE.MeshBasicMaterial({ color: 0xff8a3a }), gg);
      nd.geometry.translate(0, 0.016, 0.001); nd.rotation.z = 0.08 * 1.4 * Math.PI;
      const dl = new THREE.PointLight(0xffa860, 0.4, 0.8, 2); dl.position.set(-0.25, 1.05, -0.3); c.add(dl);
      return { group: c, needle: nd };
    }
    const cabParts = buildCab(rig), cab = cabParts.group, needle = cabParts.needle;
    const lotCab = buildCab(carBody).group; lotCab.visible = false;
    function seated(on) { lotCab.visible = on; shell.forEach(function (m) { m.visible = !on; }); }
    rig.add(new THREE.HemisphereLight(0x3a4560, 0x141210, 0.7));
    const sun = new THREE.DirectionalLight(0xffe0c0, 0.7); sun.position.set(-20, 30, 10); rig.add(sun);
    const steamTex = K.canvasTex(64, 64, function (g) { const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, "rgba(240,240,240,0.7)"); gr.addColorStop(1, "rgba(240,240,240,0)"); g.fillStyle = gr; g.fillRect(0, 0, 64, 64); });
    const steam = [];
    for (let i = 0; i < 26; i++) { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: steamTex, transparent: true, depthWrite: false, opacity: 0 })); cab.add(s); steam.push({ s: s, t: -i * 0.18 }); }

    // ---------- Fade to black for the time cuts ----------
    const fade = document.createElement("div");
    fade.style.cssText = "position:fixed;inset:0;background:#000;opacity:0;pointer-events:none;transition:opacity 0.9s;z-index:40";
    document.body.appendChild(fade);
    function fadeOut(then) { fade.style.opacity = "1"; after(1.1, then); }
    function fadeIn() { fade.style.opacity = "0"; }

    // ---------- Sequencing ----------
    let gen = 0; // bumped on every phase change and on end, so stale callbacks do nothing
    let phase = null;
    const local = {};
    function later(sec, fn) { const g = gen; after(sec, function () { if (g === gen) fn(); }); }
    function lineSec(text) { return 0.6 + text.split(/\s+/).length / 2.6; }
    // Plays one line and calls done when it ends: on "epiphany:voice-ended" for voiced lines, else after its length.
    function play(id, done) {
      const line = STORY.LINES[id]; const g = gen;
      let fired = false;
      function fin() { if (fired) return; fired = true; window.removeEventListener("epiphany:voice-ended", fin); if (done && g === gen) done(); }
      if (line.kind !== "p") window.addEventListener("epiphany:voice-ended", fin);
      K.line(id);
      after(lineSec(line.text) + (line.kind === "p" ? 0.2 : 2.5), fin);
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
    // Walks to a spot, or along a list of spots; local.spot is the destination from the first step.
    function walk(names, done) {
      const list = [].concat(names), g = gen;
      local.spot = list[list.length - 1];
      (function leg(i) {
        if (g !== gen) return;
        if (i >= list.length) { if (done) done(); return; }
        K.enterStation(spot[list[i]]);
        after(spot[list[i]].blend + 0.05, function () { leg(i + 1); });
      })(0);
    }
    function advance(id) {
      const r = SIM.prologueAdvance(ctx.getState(), id);
      if (!r.ok) return false;
      ctx.setState(r.state);
      gen++;
      if (r.handedOff) finish(); else enterPhase(r.state.prologue.phase);
      return true;
    }
    function on(id) { return K.isPrologue() && phase === id; }
    function item(id, label, m, when, action) { K.addItem({ id: "pro_" + id, label: label, mesh: m, station: "any", when: function () { return K.isPrologue() && when(); }, action: action }); }

    function enterPhase(id) {
      phase = id;
        const v = ctx.getState();
      if (id === "lot" || id === "clock_in") { clockText = hhmm(v.clockMin); drawClock(); }
      if (id === "lot") {
        K.enterStation(Object.assign({}, spot.seat, { blend: 0.01 })); seated(true);
        later(1.0, function () { chain(["n_pro_open", 0.5, "p_pro_early"]); });
      } else if (id === "clock_in") {
        walk(["doorOut", "doorIn", "clock"], function () { after(1.0, function () { K.line("p_pro_flyer"); after(2.8, function () { K.line("p_pro_nothing"); }); }); });
      } else if (id === "press") {
        local.moved = 0; local.running = true;
        if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_floor");
        walk("work");
      } else if (id === "follow") {
        local.running = false; local.winding = 0;
        tween(3, function (k) { local.winding = k; });
        if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_plant_stopped");
        K.enterStation(spot.work);
        later(2, function () { play("p_pro_stopped"); });
        later(3.5, function () {
          walkPerson(dale, [-6.8, -41.0], [2.6, -38.4], 4, function () { walkPerson(dale, [2.6, -38.4], [2.0, -33.2], 2.4, function () { chain(["v_pro_dale_office", 0.3, "p_pro_minute"], function () { local.followReady = true; walkPerson(dale, [2.0, -33.2], [2.6, -38.4], 2.4, function () { walkPerson(dale, [2.6, -38.4], [-7.0, -43.6], 5); }); }); }); });
        });
      } else if (id === "take_envelope") {
        walk("chair", function () {
          chain(["v_pro_linda_seat", 0.4, "v_pro_linda_cut", 0.4, "v_pro_dale_work", 0.4, "p_pro_eleven", 0.4, "v_pro_linda_envelope"], function () { local.envelopeReady = true; });
        });
      } else if (id === "return_badge") {
        badgeHeld.visible = true;
        play("v_pro_linda_badge", function () { local.badgeReady = true; });
      } else if (id === "walk_out") {
        chain(["v_pro_dale_sorry", 0.6], function () { later(0.3, function () { play("p_pro_dont_look"); }); walk("aisle", function () { local.lockerReady = true; }); });
      } else if (id === "drive") {
        runDrive();
      }
    }
    function hhmm(min) { const m = Math.round(min) % 1440; return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0"); }
    function walkPerson(p, from, to, sec, done) {
      p.lookAt(ORIGIN[0] + to[0], 0, to[1]);
      tween(sec, function (k) { const e = ease(k); p.position.set(from[0] + (to[0] - from[0]) * e, Math.abs(Math.sin(k * sec * 6)) * 0.03, from[1] + (to[1] - from[1]) * e); }, done);
    }

    // ---------- What E does in each phase ----------
    item("car_door", "Door", carDoor, function () { return (phase === "lot" && local.spot !== "byCar") || (phase === "walk_out" && local.spot === "outside"); }, function () {
      if (phase === "lot") { seated(false); walk("byCar"); return; }
      seated(true);
      walk("seat", function () { fadeOut(function () { advance("walk_out"); later(0.4, fadeIn); }); });
    });
    item("staff_door", "Door", staffDoor, function () { return phase === "lot" && local.spot === "byCar"; }, function () { advance("lot"); });
    item("time_clock", "Time clock", timeClock, function () { return phase === "clock_in" && local.spot === "clock"; }, function () {
      clockText = "IN " + hhmm(ctx.getState().clockMin); drawClock(); K.blip(1800, 1800, 0.08, 0.05, "square");
      later(0.8, function () { advance("clock_in"); });
    });
    item("locker", "Locker", myLocker, function () { return (phase === "clock_in" && local.spot === "clock") || (phase === "walk_out" && local.lockerReady); }, function () {
      if (phase === "clock_in") { // glasses and gloves; no state change
        tween(0.5, function (k) { myLocker.userData.pivot.rotation.y = -1.6 * ease(k); });
        later(1.4, function () { tween(0.5, function (k) { myLocker.userData.pivot.rotation.y = -1.6 * (1 - ease(k)); }); });
        return;
      }
      if (local.spot !== "locker") { walk("locker"); return; }
      local.lockerReady = false;
      tween(0.5, function (k) { myLocker.userData.pivot.rotation.y = -1.6 * ease(k); }, function () {
        thermos.visible = false; photo.visible = false; bag.visible = true;
        play("p_pro_money", function () {
          walk("passClock", function () { play("p_pro_badge", function () { walk(["doorIn", "outside"], function () { play("p_pro_okay"); }); }); });
        });
      });
    });
    item("bracket", "Bracket", conveyorEnd, function () { return phase === "press" && local.spot === "work" && !local.carrying; }, function () {
      local.carrying = true;
      const b = conveyor[conveyor.length - 1];
      const from = b.position.clone(), to = new THREE.Vector3(4.0 + (local.moved % 3) * 0.18 - 0.2, 0.12 + Math.floor(local.moved / 3) * 0.05, -34.4 + (local.moved % 2) * 0.2 - 0.1);
      tween(0.7, function (k) { const e = ease(k); b.position.lerpVectors(from, to, e); b.position.y += Math.sin(k * Math.PI) * 0.35; b.rotation.z = e * 1.4; }, function () {
        tubPile.push(b); conveyor.pop();
        const nb = mesh(bracketGeo.clone(), bracketMat, root); nb.position.set(0.9, 0.91, -34.45); conveyor.unshift(nb);
        local.moved++; local.carrying = false; K.burst(0.05, 0.12, "bandpass", 2400, 4);
        if (local.moved === 4) play("p_pro_rhythm");
        if (local.moved === PRESS_N) { local.running = false; fadeOut(function () { advance("press"); later(1.0, fadeIn); }); }
      });
    });
    item("dale", "Follow", dale, function () { return phase === "follow" && local.followReady; }, function () { local.followReady = false; walk(["floorMid", "officeDoor"], function () { advance("follow"); }); });
    item("envelope", "Envelope", envelope, function () { return phase === "take_envelope" && local.envelopeReady; }, function () {
      local.envelopeReady = false;
      const from = envelope.position.clone();
      tween(0.6, function (k) { envelope.position.lerpVectors(from, new THREE.Vector3(-8.0, 1.0, -42.35), ease(k)); envelope.rotation.x = -0.6 * ease(k); }, function () { later(0.4, function () { advance("take_envelope"); }); });
    });
    item("desk", "Badge", deskHit, function () { return phase === "return_badge" && local.badgeReady; }, function () {
      local.badgeReady = false; badgeHeld.visible = false; badgeDesk.visible = true;
      K.burst(0.03, 0.1, "bandpass", 1500, 2);
      later(0.6, function () { advance("return_badge"); });
    });

    // ---------- The drive home, about 25 s ----------
    let drive = null;
    function runDrive() {
      root.visible = false; rig.visible = true;
      drive = { t: 0, x: 0, v: 14, gaugeK: 0.42, said: {} };
      K.enterStation(spot.drive); local.spot = "drive";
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
      needle.rotation.z = (0.5 - d.gaugeK) * 1.4 * Math.PI; // the dial spans 252 degrees, C at lower left
      cab.position.y = Math.sin(d.t * 17) * 0.0025 * (d.v / 14) + (d.v === 0 ? Math.sin(d.t * 31) * 0.0012 : 0);
      steam.forEach(function (p) {
        if (d.t < 18) { p.s.material.opacity = 0; return; }
        p.t += dt;
        if (p.t > 2.6) p.t = 0;
        const k = Math.max(0, p.t) / 2.6;
        p.s.position.set(Math.sin(p.t * 7 + p.s.id) * 0.3, 0.8 + k * 1.1, -1.9 + k * 0.6);
        p.s.scale.setScalar(0.25 + k * 0.9);
        p.s.material.opacity = Math.min(0.55, (d.t - 18) * 0.3) * Math.sin(k * Math.PI);
      });
    }

    // Saturday in the garage: Friday's grocery bag (thermos and photo) on the floor by the bench, after a played prologue.
    const garageBag = new THREE.Group(); K.group.add(garageBag);
    box(0.3, 0.32, 0.16, 0xc8b48a, 0, 0.16, 0, garageBag, { roughness: 0.95 });
    box(0.07, 0.1, 0.07, 0x2f6b4c, 0.05, 0.36, 0.02, garageBag, { metalness: 0.6, roughness: 0.35 });
    garageBag.position.set(1.85, K.surfaceY(1.85, -2.05), -2.05); garageBag.rotation.y = 0.4;
    K.onTick(function (dt, elapsed) {
      const st = ctx.getState();
      garageBag.visible = !K.isPrologue() && !!(st.prologue && st.prologue.phase === "done");
      if (!K.isPrologue()) return;
      // The line runs: rams cycle and the out-conveyor creeps while it runs, and wind down when it stops.
      const speed = local.running ? 1 : Math.max(0, 1 - (local.winding || 0));
      local.pressT = (local.pressT || 0) + dt * speed;
      rams.forEach(function (r, i) { r.position.y = 3.0 - 1.15 * Math.max(0, Math.sin(local.pressT * 2.4 + i * 1.3)); });
      andon[0].material.emissiveIntensity = phase === "lot" || phase === "clock_in" || phase === "press" ? 2.2 : 0.05;
      andon[1].material.emissiveIntensity = phase === "follow" && speed < 0.05 ? 1.6 + Math.sin(elapsed * 6) * 0.6 : 0.05;
      if (phase === "press" && local.running && !local.carrying) {
        const lead = conveyor[conveyor.length - 1];
        if (lead.position.x < 3.1) conveyor.forEach(function (b) { b.position.x += dt * 0.18; });
      }
      if (drive && phase === "drive") tickDrive(dt);
    });

    let savedFog = null;
    K.addPrologue({
      start: function () {
        gen++;
        root.visible = true; rig.visible = false;
        if (K.scene.fog && K.scene.fog.density !== undefined) { savedFog = K.scene.fog.density; K.scene.fog.density = 0.012; }
        enterPhase(ctx.getState().prologue.phase);
        later(0.2, fadeIn);
      },
      end: function () {
        gen++; phase = null; drive = null;
        root.visible = false; rig.visible = false;
        if (savedFog !== null && K.scene.fog) K.scene.fog.density = savedFog;
        later(0.5, fadeIn);
      }
    });
    function finish() {
      K.endPrologue();
      if (ctx.audio && ctx.audio.playAmbience) ctx.audio.playAmbience("a_garage_morning");
    }
    K.debug.prologue = function () { return { phase: phase, spot: local.spot, moved: local.moved, ready: { follow: !!local.followReady, envelope: !!local.envelopeReady, badge: !!local.badgeReady, locker: !!local.lockerReady }, drive: drive ? Math.round(drive.t * 10) / 10 : null }; };
  });
})();
