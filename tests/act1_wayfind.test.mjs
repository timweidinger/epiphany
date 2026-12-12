import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const way = require("../act1_wayfind.js");

test("The outline stays up until the player is close and looking at it, the arrow until the player is there, and the X-ray cube stays off", () => {
  assert.deepEqual(way.decide(20, 1), { show: true, xray: false, arrow: true });
  assert.deepEqual(way.decide(3, 0.2), { show: true, xray: false, arrow: true }, "close but looking away");
  assert.deepEqual(way.decide(3, 0.99), { show: false, xray: false, arrow: true }, "close and looking: the outline goes, the arrow stays");
  assert.deepEqual(way.decide(1.5, 0.2), { show: true, xray: false, arrow: false }, "within reach: arrived");
  assert.equal(way.decide(31, 1).xray, false);
});

test("The stall hint shows once per destination after 20 s, and walking closer restarts the clock", () => {
  let st = null, r;
  for (let t = 0; t < 19; t++) { r = way.stall(st, "lot", 40, 1); st = r.st; assert.equal(r.hint, false); }
  r = way.stall(st, "lot", 38, 1); st = r.st; assert.equal(r.hint, false, "2 m closer: progress");
  for (let t = 0; t < 18; t++) { r = way.stall(st, "lot", 38, 1); st = r.st; assert.equal(r.hint, false); }
  r = way.stall(st, "lot", 38, 1.5); assert.equal(r.hint, true);
  st = Object.assign(r.st, { shown: true });
  r = way.stall(st, "lot", 38, 30); assert.equal(r.hint, false, "once per destination");
  r = way.stall(r.st, "clock_in", 10, 21); assert.equal(r.hint, true, "a new destination starts its own clock");
});

test("The edge arrow points at an off-screen destination from the screen's edge, and at the back when it is behind", () => {
  assert.equal(way.edge(0.2, 0.1, false, 1000, 600, 30), null, "on screen: no arrow");
  const right = way.edge(3, 0, false, 1000, 600, 30);
  assert.deepEqual([right.x, right.y, Math.abs(right.angle)], [970, 300, 0]);
  const behind = way.edge(0.1, 0, true, 1000, 600, 30);
  assert.equal(behind.x, 30, "behind and slightly right: the arrow sits at the left edge");
});

test("Wayfinding uses refined 1995 warm amber-brass micro-markers and subtle Fresnel/perimeter rims", () => {
  assert.equal(way.COLOR, 0xdca852, "wayfinder uses warm amber-brass tone instead of arcade neon cyan");
  assert.ok(way.MARKER_SVG.includes("#dfb364") && !way.MARKER_SVG.includes("#2ee6ff"), "SVG micro-marker uses warm amber-brass");
  const carProfile = way.rimProfile({ key: "to_car:Your car", place: "Your car", rim: /^gw_car_paint$/ });
  assert.equal(carProfile.mode, "fresnel");
  assert.equal(carProfile.fillOpacity, 0, "car hood and roof get zero flat wash");
  assert.ok(carProfile.rimPower >= 3.0 && carProfile.rimBase <= 0.30, "restrained grazing Fresnel rim");

  const doorProfile = way.rimProfile({ key: "lot:Plant door", place: "Plant door", rim: null });
  assert.equal(doorProfile.mode, "perimeter");
  assert.equal(doorProfile.fillOpacity, 0, "entrance door gets zero solid wash over steel and vision glass");
  assert.ok(doorProfile.lineBase > 0 && doorProfile.lineBase <= 0.30 && doorProfile.rimPower >= 3.5, "door uses subtle perimeter edges and Fresnel rim");

  const propProfile = way.rimProfile({ key: "clock_in:Time clock", place: "Time clock", rim: null });
  assert.equal(propProfile.mode, "shell");
  assert.ok(propProfile.fillOpacity > 0 && propProfile.fillOpacity <= 0.06, "small non-door props keep restrained shell highlight");

  // Minimal Three.js mock to verify create() leaves shared gw_car_paint untouched and emits only FrontSide Fresnel shells.
  class Vec3 {
    constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; }
    set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; }
    copy(v) { this.x = v.x; this.y = v.y; this.z = v.z; return this; }
    clone() { return new Vec3(this.x, this.y, this.z); }
    sub(v) { this.x -= v.x; this.y -= v.y; this.z -= v.z; return this; }
    length() { return Math.hypot(this.x, this.y, this.z); }
    normalize() { const l = this.length() || 1; this.x /= l; this.y /= l; this.z /= l; return this; }
    dot(v) { return this.x * v.x + this.y * v.y + this.z * v.z; }
    project() { return this.set(0, 0, 0.5); }
  }
  class Box3 {
    constructor() { this.min = new Vec3(Infinity, Infinity, Infinity); this.max = new Vec3(-Infinity, -Infinity, -Infinity); }
    makeEmpty() { this.min.set(Infinity, Infinity, Infinity); this.max.set(-Infinity, -Infinity, -Infinity); return this; }
    isEmpty() { return this.min.x > this.max.x; }
    expandByObject() { this.min.set(-1, 0, -2); this.max.set(1, 1.5, 2); return this; }
    getCenter(t) { return t.set(0, 0.75, 0); }
    getSize(t) { return t.set(2, 1.5, 4); }
    distanceToPoint(p) { return Math.hypot(p.x, p.y - 0.75, p.z); }
  }
  class Sphere { constructor(r = 1) { this.radius = r; } copy(s) { this.radius = s.radius; return this; } applyMatrix4() { return this; } }
  class Ray { set() { return this; } intersectsBox() { return false; } }
  class Obj {
    constructor(name = "") { this.name = name; this.children = []; this.position = new Vec3(); this.scale = new Vec3(1, 1, 1); this.visible = true; this.userData = {}; this.matrix = { copy() {} }; this.matrixWorld = {}; }
    add(c) { this.children.push(c); }
    remove(c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); }
    updateWorldMatrix() {}
    traverse(fn) { fn(this); this.children.forEach((c) => c.traverse(fn)); }
  }
  class Mesh extends Obj { constructor(g, m) { super(); this.isMesh = true; this.geometry = g; this.material = m; } }
  const THREE = {
    FrontSide: 0, BackSide: 1, GreaterDepth: 5,
    Color: class { constructor(c) { this.hex = c; } },
    ShaderMaterial: class { constructor(o) { Object.assign(this, o); } },
    LineBasicMaterial: class { constructor(o) { Object.assign(this, o); } },
    BoxGeometry: class {}, EdgesGeometry: class {},
    Group: Obj, Mesh, LineSegments: Obj, Box3, Vector3: Vec3, Ray, Sphere
  };

  const sharedPaint = { name: "gw_car_paint", color: 0x1e3322, emissive: 0x000000, opacity: 1, visible: true };
  const hood = new Mesh({ attributes: { normal: true }, boundingSphere: { radius: 0.9 } }, sharedPaint);
  const door = new Mesh({ attributes: { normal: true }, boundingSphere: { radius: 0.7 } }, sharedPaint);
  const carRoot = new Obj("car_root");
  carRoot.uuid = "car-uuid-1";
  carRoot.add(hood);
  carRoot.add(door);

  const scene = new Obj("scene");
  const camera = { position: new Vec3(0, 1.6, 12), getWorldDirection: (t) => t.set(0, 0, -1) };
  const arrow = { style: { display: "none", transform: "" } };
  const place = { textContent: "" };
  const prevWin = globalThis.window;
  globalThis.window = { innerWidth: 1600, innerHeight: 900 };
  try {
    const wf = way.create({ THREE, scene, camera, arrow, place, notice: () => true });
    wf.update(0.5, { key: "to_car:Your car", obj: carRoot, place: "Your car", hint: "Get to your car.", rim: /^gw_car_paint$/ }, 1.0);
    const cueGroup = scene.children.find((c) => c.name === "act1_wayfind_cue");
    assert.equal(wf.view().mode, "fresnel");
    assert.equal(cueGroup.children.length, 2, "one FrontSide Fresnel rim mesh per car paint mesh, no BackSide/tint duplicates");
    for (const s of cueGroup.children) {
      assert.equal(s.material.side, THREE.FrontSide, "vehicle cue uses FrontSide Fresnel only, never BackSide extrusion");
      assert.ok(s.material.fragmentShader.includes("pow(1.0 - ndv"), "vehicle cue uses grazing Fresnel rim falloff");
    }
    assert.strictEqual(hood.material, sharedPaint, "car hood keeps its original material reference");
    assert.strictEqual(door.material, sharedPaint, "car door keeps its original material reference");
    assert.equal(sharedPaint.color, 0x1e3322, "shared gw_car_paint color is never mutated");
    assert.equal(sharedPaint.emissive, 0x000000, "shared gw_car_paint emissive is never mutated");
  } finally {
    if (prevWin === undefined) delete globalThis.window; else globalThis.window = prevWin;
  }
});

test("Wayfinding wall-occlusion routes through visible doorway thresholds and suppresses through-wall chevrons", () => {
  const cam = { x: 0, y: 1.6, z: -13.15 };
  const target = { x: 18.9, y: 1.1, z: -11.04 };
  const wpTurn = { x: 1.05, y: 1.38, z: -11.5 };
  const wpDoor = { x: 18.75, y: 1.38, z: -11.5 };

  // Direct line of sight clear -> uses direct target.
  const clear = way.pickAnchor(cam, target, [wpTurn, wpDoor], () => false);
  assert.deepEqual(clear, { pos: target, occluded: false, viaWaypoint: false });

  // Target & far doorway occluded behind corridor wall, but corridor turn threshold is visible -> routes to wpTurn.
  const routed = way.pickAnchor(cam, target, [wpTurn, wpDoor], (_a, b) => b.x > 5);
  assert.deepEqual(routed, { pos: wpTurn, occluded: false, viaWaypoint: true });

  // Everything occluded behind solid wall -> marks occluded so on-screen chevron never bleeds onto BADGE IN placard.
  const blocked = way.pickAnchor(cam, target, [wpTurn, wpDoor], () => true);
  assert.deepEqual(blocked, { pos: target, occluded: true, viaWaypoint: false });

  // Verify create().update() hides the on-screen 2D chevron when occluded behind a solid wall.
  class Vec3 {
    constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; }
    set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; }
    copy(v) { this.x = v.x; this.y = v.y; this.z = v.z; return this; }
    clone() { return new Vec3(this.x, this.y, this.z); }
    sub(v) { this.x -= v.x; this.y -= v.y; this.z -= v.z; return this; }
    length() { return Math.hypot(this.x, this.y, this.z); }
    normalize() { const l = this.length() || 1; this.x /= l; this.y /= l; this.z /= l; return this; }
    dot(v) { return this.x * v.x + this.y * v.y + this.z * v.z; }
    project() { return this.set(0.05, 0.1, 0.5); }
  }
  class Box3 {
    constructor() { this.min = new Vec3(Infinity, Infinity, Infinity); this.max = new Vec3(-Infinity, -Infinity, -Infinity); }
    makeEmpty() { this.min.set(Infinity, Infinity, Infinity); this.max.set(-Infinity, -Infinity, -Infinity); return this; }
    isEmpty() { return this.min.x > this.max.x; }
    expandByObject() { this.min.set(18.5, 0, -11.5); this.max.set(19.3, 2.1, -10.6); return this; }
    getCenter(t) { return t.set(18.9, 1.05, -11.05); }
    getSize(t) { return t.set(0.8, 2.1, 0.9); }
    distanceToPoint(p) { return Math.hypot(p.x - 18.9, p.y - 1.05, p.z + 11.05); }
  }
  class Sphere { constructor(r = 1) { this.radius = r; } copy(s) { this.radius = s.radius; return this; } applyMatrix4() { return this; } }
  class Ray { set() { return this; } intersectsBox() { return false; } }
  class Obj {
    constructor(name = "") { this.name = name; this.children = []; this.position = new Vec3(); this.scale = new Vec3(1, 1, 1); this.visible = true; this.userData = {}; this.matrix = { copy() {} }; this.matrixWorld = {}; }
    add(c) { this.children.push(c); }
    remove(c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); }
    updateWorldMatrix() {}
    traverse(fn) { fn(this); this.children.forEach((c) => c.traverse(fn)); }
  }
  const THREE = {
    FrontSide: 0, BackSide: 1, GreaterDepth: 5,
    Color: class { constructor(c) { this.hex = c; } },
    ShaderMaterial: class { constructor(o) { Object.assign(this, o); } },
    LineBasicMaterial: class { constructor(o) { Object.assign(this, o); } },
    BoxGeometry: class {}, EdgesGeometry: class {},
    Group: Obj, Mesh: Obj, LineSegments: Obj, Box3, Vector3: Vec3, Ray, Sphere
  };
  const scene = new Obj("scene");
  const camera = { position: new Vec3(0, 1.6, -13.15), getWorldDirection: (t) => t.set(1, 0, 0) };
  const arrow = { style: { display: "block", opacity: "0.88", transform: "" } };
  const place = { textContent: "" };
  const doorRoot = new Obj("plant_entrance_men_locker_door");
  doorRoot.uuid = "door-uuid-1";
  const prevWin = globalThis.window;
  globalThis.window = { innerWidth: 1600, innerHeight: 900 };
  try {
    const wf = way.create({ THREE, scene, camera, arrow, place, notice: () => true });
    wf.update(0.5, { key: "locker_room:Locker room", obj: doorRoot, place: "Locker room", hint: "Head down the hall.", isOccluded: () => true }, 1.0);
    assert.equal(wf.view().occluded, true, "reports occluded state");
    assert.equal(arrow.style.display, "none", "hides on-screen chevron when target is behind a solid wall");
  } finally {
    if (prevWin === undefined) delete globalThis.window; else globalThis.window = prevWin;
  }
});
