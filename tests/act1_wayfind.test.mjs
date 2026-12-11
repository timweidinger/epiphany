import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const way = require("../act1_wayfind.js");

test("The outline stays up until the player is close and looking at it, the arrow until the player is there, and the ghost shows only within 30 m", () => {
  assert.deepEqual(way.decide(20, 1), { show: true, xray: true, arrow: true });
  assert.deepEqual(way.decide(3, 0.2), { show: true, xray: true, arrow: true }, "close but looking away");
  assert.deepEqual(way.decide(3, 0.99), { show: false, xray: true, arrow: true }, "close and looking: the outline goes, the arrow stays");
  assert.deepEqual(way.decide(1.5, 0.2), { show: true, xray: true, arrow: false }, "within reach: arrived");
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
