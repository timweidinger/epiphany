import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const fpControls = require("../fp_controls.js");

const prologueSrc = readFileSync(new URL("../act1_prologue.js", import.meta.url), "utf8");
const gameHtml = readFileSync(new URL("../game.html", import.meta.url), "utf8");

test("Flyer close-up does not auto-exit after lines or on a timer, and exposes manual Back dismissal", () => {
  assert.doesNotMatch(prologueSrc, /\bSHOT_MAX\b/, "flyer close-up must not have a SHOT_MAX auto-exit timeout");
  assert.doesNotMatch(
    prologueSrc,
    /play\("p_pro_nothing",\s*function\s*\(\)\s*\{\s*later\([^)]*endShot/,
    "flyer close-up must not schedule endShot automatically after p_pro_nothing"
  );
  assert.match(prologueSrc, /function dismissShot\(\)/, "act1_prologue.js defines dismissShot()");
  assert.match(prologueSrc, /dismissShot:\s*dismissShot/, "prologueRt exposes dismissShot");
  assert.match(prologueSrc, /id = "proShotBack"/, "act1_prologue.js creates the #proShotBack cue");
  assert.match(prologueSrc, /item\("plant_entrance_flyer",\s*"Flyer"/, "flyer can be re-inspected via E Flyer");
});

test("game.html wires prologue close-up Back dismissal ahead of first person and pause handling", () => {
  const idxPro = gameHtml.indexOf('gameKeys.add("prologue close-up"');
  const idxLeave = gameHtml.indexOf('gameKeys.add("leave station"');
  const idxFp = gameHtml.indexOf('gameKeys.add("first person"');
  assert.ok(idxPro > 0, "gameKeys has a prologue close-up handler");
  assert.ok(idxPro < idxLeave && idxPro < idxFp, "prologue close-up runs ahead of leave station and first person");
  assert.match(gameHtml, /#proShotBack\b/, "game.html includes styling for #proShotBack");
});

test("Key dispatcher: Esc, E, and Backspace dismiss the flyer close-up only and never reach first-person pause", () => {
  const keys = fpControls.createKeyDispatcher();
  let inShot = true;
  let dismissed = 0;
  let fpCalls = 0;

  keys.add("prologue close-up", (e) => {
    if (!inShot) return false;
    const k = (e.key || "").toLowerCase();
    if (k === "escape" || k === "e" || k === "backspace") {
      if (!e.repeat) {
        dismissed++;
        inShot = false;
      }
      return true;
    }
    if (k === "w" || k === "a" || k === "s" || k === "d" || k === "c" || k === "tab") return true;
    return false;
  });
  keys.add("first person", () => {
    fpCalls++;
    return true;
  });

  function press(key, repeat = false) {
    let prevented = false;
    let stopped = false;
    const ev = {
      key,
      repeat,
      preventDefault() { prevented = true; },
      stopImmediatePropagation() { stopped = true; }
    };
    const by = keys.handle(ev);
    return { by, prevented, stopped };
  }

  // Movement key is swallowed while held in the flyer close-up.
  const moveRes = press("w");
  assert.equal(moveRes.by, "prologue close-up");
  assert.equal(inShot, true, "W does not exit the flyer close-up");
  assert.equal(fpCalls, 0);

  // Repeated Escape does not dismiss; fresh Escape dismisses without touching first person.
  const repEsc = press("Escape", true);
  assert.equal(repEsc.by, "prologue close-up");
  assert.equal(inShot, true);
  const escRes = press("Escape");
  assert.equal(escRes.by, "prologue close-up");
  assert.equal(escRes.prevented, true);
  assert.equal(escRes.stopped, true);
  assert.equal(inShot, false);
  assert.equal(dismissed, 1);
  assert.equal(fpCalls, 0, "Esc leaving flyer close-up must never reach first-person pause handler");

  // Once dismissed, Escape reaches first-person normally.
  const escAfter = press("Escape");
  assert.equal(escAfter.by, "first person");
  assert.equal(fpCalls, 1);

  // Re-opening flyer close-up: E and Backspace also dismiss cleanly without reaching first person.
  inShot = true;
  assert.equal(press("e").by, "prologue close-up");
  assert.equal(inShot, false);
  assert.equal(dismissed, 2);
  assert.equal(fpCalls, 1);

  inShot = true;
  assert.equal(press("Backspace").by, "prologue close-up");
  assert.equal(inShot, false);
  assert.equal(dismissed, 3);
  assert.equal(fpCalls, 1);
});
