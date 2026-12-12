import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const hud = require("../epiphany_hud.js");
const world = require("../world_state.js");
const sim = require("../sim.js");

const VIEWPORTS = [[1280, 720], [1440, 900], [1920, 1080], [844, 390], [390, 844]];

test("Tooltips never leave the viewport, for any target position, tooltip size or cursor", () => {
  for (const [vw, vh] of VIEWPORTS) {
    for (const [tw, th] of [[150, 40], [320, 180], [320, 420], [600, 900]]) {
      for (let x = -20; x <= vw; x += Math.round(vw / 9)) {
        for (let y = -20; y <= vh; y += Math.round(vh / 7)) {
          const target = { left: x, top: y, right: x + 36, bottom: y + 34, width: 36, height: 34 };
          for (const cursor of [null, { x: x + 10, y: y + 10 }]) {
            const p = hud.placeTip(target, tw, th, vw, vh, cursor);
            const where = `${vw}x${vh} tip ${tw}x${th} target ${x},${y} ${cursor ? "cursor" : "anchored"}`;
            assert.ok(p.x >= 0 && p.y >= 0, "tooltip starts inside: " + where);
            assert.ok(p.x + p.w <= vw && p.y + p.h <= vh, "tooltip ends inside: " + where);
          }
        }
      }
    }
  }
});

test("An anchored tooltip does not cover its own target when there is room beside it", () => {
  const target = { left: 600, top: 12, right: 636, bottom: 46, width: 36, height: 34 };
  const p = hud.placeTip(target, 260, 120, 1280, 720, null);
  assert.equal(p.side, "below");
  assert.ok(p.y >= target.bottom, "tooltip sits under a top-bar button");
  const low = { left: 600, top: 670, right: 640, bottom: 710, width: 40, height: 40 };
  assert.equal(hud.placeTip(low, 260, 120, 1280, 720, null).side, "above");
});

test("The objective line stays short in every phase and carries the world model's progress", () => {
  let s = sim.startAct1(sim.createInitialState());
  const seen = [];
  const check = (state) => {
    const model = world.getHudModel(state);
    const line = hud.objectiveLine(model);
    seen.push(line.text);
    assert.ok(line.text.split(/\s+/).length <= 6, `"${line.text}" is at most 6 words`);
    assert.ok(model.objective.text.length > line.text.length, "the full sentence stays available for the tooltip");
    return line;
  };
  let line = check(s);
  assert.equal(line.count, "0/20");
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  assert.equal(check(s).count, "", "no counter once every part is seated");
  s = sim.completeDynoNow(s).state;
  check(s);
  s = sim.packAndShipPrototype(s).state;
  check(s);
  s = sim.sleepAndWake(s).state;
  check(s);
  const called = sim.answerPhone(s).state;
  assert.equal(check(sim.acceptPilotPO(called).state).text, "Act 1 complete", "with only Act 1 unlocked the run ends here");
  sim.setActsUnlocked(5);
  try {
    line = check(sim.acceptPilotPO(called).state);
  } finally {
    sim.setActsUnlocked(sim.ACTS_UNLOCKED_DEFAULT);
  }
  assert.equal(line.text, "Ship 12 valves");
  assert.equal(line.count, "0/12");
  assert.equal(line.pct, 0);
  assert.ok(new Set(seen).size >= 6, "each step of Act 1 gets its own wording");
});

test("Decluttered world labels never overlap each other and never leave their bounds", () => {
  const bounds = { left: 8, top: 60, right: 1272, bottom: 660 };
  const items = [];
  for (let i = 0; i < 8; i++) items.push({ x: 400 + i * 9, y: 300 + (i % 3) * 4, w: 44, h: 22 });
  items.push({ x: 10, y: 300, w: 44, h: 22 });
  items.push({ x: 640, y: 40, w: 44, h: 22 });
  const placed = hud.declutterLabels(items, bounds);
  const boxes = placed.map((p, i) => ({ ...p, w: items[i].w, h: items[i].h })).filter((p) => p.visible);
  assert.ok(boxes.length >= 6, "most labels in a tight cluster still show");
  assert.equal(placed[8].visible, false, "a label that would leave the left edge is hidden");
  assert.equal(placed[9].visible, false, "a label that would sit under the top bar is hidden");
  for (let i = 0; i < boxes.length; i++) {
    const a = boxes[i];
    assert.ok(a.left >= bounds.left && a.top >= bounds.top && a.left + a.w <= bounds.right && a.top + a.h <= bounds.bottom);
    for (let j = i + 1; j < boxes.length; j++) {
      const b = boxes[j];
      const overlap = a.left < b.left + b.w && a.left + a.w > b.left && a.top < b.top + b.h && a.top + a.h > b.top;
      assert.equal(overlap, false, `labels ${i} and ${j} overlap`);
    }
  }
});

test("Every scene HUD is built on the shared kit and the standing hard rules hold", () => {
  const read = (f) => fs.readFileSync(path.join(ROOT, f), "utf8");
  const kit = read("epiphany_hud.js");
  assert.equal(kit.includes("\u2014"), false, "epiphany_hud.js has zero em dashes");
  assert.equal(/border-left\s*:/.test(kit), false, "epiphany_hud.js has zero border-left stripes");
  assert.ok(read("build.sh").includes("cp epiphany_hud.js dist/epiphany_hud.js"), "build.sh ships the HUD kit");
  const game = read("game.html");
  assert.ok(game.includes('<script src="epiphany_hud.js"></script>'), "game.html loads the HUD kit");
  assert.ok(game.includes('HUD.initRoot(document.getElementById("hud"))'), "the garage HUD uses the kit");
  for (const f of ["depot_lot_3d.js", "pitch_room_3d.js", "factory_3d.js"]) {
    const src = read(f);
    assert.ok(src.includes("K.initRoot(hudRoot)"), f + " builds its HUD on the kit");
    assert.ok(src.includes('class="epiR-top'), f + " puts its status and navigation in the top region");
    assert.ok(src.includes('class="epiR-dock"'), f + " docks its panel in the dock region");
  }
  for (const f of ["game.html", "depot_lot_3d.js", "pitch_room_3d.js", "factory_3d.js", "act2_ui.js", "sim.js", "act2_hustle.js", "story_beats.js"]) {
    assert.equal(/Home Depot/.test(read(f)), false, f + " uses the invented name Home Supply Depot");
  }
  assert.ok(kit.includes("body.epi-loading #fpSettings"), "epiphany_hud.js hides #fpSettings while loading");
  assert.ok(kit.includes("body.epiHoldingTool #controlsCard"), "epiphany_hud.js hides #controlsCard while holding a discovery tool");
  assert.ok(kit.includes("body.workbenchActive #subtitleBar, body.epiIdle.workbenchActive #subtitleBar { opacity: 1 !important; }"), "workbench subtitles stay full contrast");
  assert.ok(game.includes("grid-template-columns: repeat(2, minmax(0, 1fr))") && game.includes("width: min(374px, calc(100vw - 16px))"), "mobile portrait dyno telemetry bar uses compact 2x2 layout inside viewport");
  assert.ok(game.includes("body.epiProSeated #crosshair") && game.includes("body.epiCinematic #crosshair"), "crosshair suppresses during seated/cinematic prologue beats");
  assert.ok(game.includes('data-move="fwd" type="button" aria-label="Move forward"><svg'), "touch d-pad uses directional chevron SVGs instead of desktop WASD letters");
  assert.equal(/data-move="fwd"[^>]*>W</.test(game), false, "touch d-pad does not render desktop W keycap");
  assert.ok(game.includes('"btnClosePhone"') && game.includes("syncTouchCloseLabels"), "touch Back labels strip [Esc] including wall phone");
  assert.ok(game.includes("isPortraitPhone"), "portrait mobile phone camera reframes both keypad and handset in view");
  assert.ok(game.includes("body:has(#act1Ending:not(.hidden)) #touchControls") && kit.includes("body:has(#act1Ending:not(.hidden)) #touchControls"), "touch controls hide cleanly behind Act 1 ending modal");
  assert.ok(game.includes("const CUE_COLOR = 0xf0a838;"), "workbench highlight uses warm 1995 shop amber #f0a838");
  assert.equal(/const CUE_COLOR = 0x2ee6ff/.test(game), false, "workbench highlight removes sci-fi cyan");
});

// The browser pass needs Playwright, Chromium with a GPU and a built dist/, so it is opt-in:
//   bash build.sh && EPIPHANY_HUD_BROWSER=1 node --test tests/hud_layout.test.mjs
const audit = await import("../tools/hud_audit.mjs");
const browserReason = process.env.EPIPHANY_HUD_BROWSER !== "1"
  ? "set EPIPHANY_HUD_BROWSER=1 to run the browser layout pass"
  : !audit.browserAvailable()
    ? "Playwright or Chromium not found"
    : !fs.existsSync(path.join(ROOT, "dist", "index.html"))
      ? "dist/ is not built"
      : false;

test("No two HUD boxes intersect and none leaves the viewport, in every scene state at every viewport", { skip: browserReason, timeout: 3600000 }, async () => {
  // Pass 1: the game as shipped (Act 1 only). Pass 2: every act unlocked, every state.
  const dist = path.join(ROOT, "dist");
  const log = (m) => console.log("  " + m);
  const locked = await audit.runAudit({ dist, stateFilter: audit.LOCKED_STATES, log: (m) => log("[act 1 only] " + m) });
  const all = await audit.runAudit({ dist, acts: 5, log });
  const errors = locked.__errors.concat(all.__errors);
  delete locked.__errors;
  delete all.__errors;
  const lockedCount = Object.keys(audit.STATES).filter((k) => audit.LOCKED_STATES.test(k)).length;
  assert.equal(Object.keys(locked).length, lockedCount * audit.VIEWPORTS.length, "every Act 1 state ran at every viewport");
  assert.equal(Object.keys(all).length, Object.keys(audit.STATES).length * audit.VIEWPORTS.length, "every state ran at every viewport");
  const problems = [];
  for (const [tag, report] of [["act 1 only", locked], ["all acts", all]]) {
    for (const k of Object.keys(report)) {
      for (const o of report[k].overlaps) problems.push(tag + " " + k + " overlap: " + o);
      for (const c of report[k].clipped) problems.push(tag + " " + k + " leaves the viewport: " + c);
    }
  }
  assert.deepEqual(errors, [], "no page errors and no state failed to load");
  assert.deepEqual(problems, [], "HUD layout problems");
});
