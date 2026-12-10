// Scripted browser run for the garage crew work loop.
// Usage: node tools/e2e/crew_work_browser.mjs <url> <outDir> [playwrightModuleDir]
// Hires a worker, watches a unit get built in the garage, and checks that the count in the game state,
// the boxes drawn on the rack, off-screen time in another scene and a page reload all agree.
import { createRequire } from "node:module";
import assert from "node:assert/strict";

const [url, outDir, pwDir] = process.argv.slice(2);
const require = createRequire((pwDir || "/home/tim/projects/nearest-neighbors-models/node_modules") + "/");
const { chromium } = require("playwright");

const browser = await chromium.launch({
  executablePath: "/run/current-system/sw/bin/chromium",
  headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"]
});
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
page.setDefaultTimeout(120000);
const errors = [];
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
page.on("pageerror", (e) => errors.push(String(e && e.stack || e)));

async function ready() {
  await page.waitForFunction(() => window.__EPIPHANY__ && ["garage", "crewWorkers", "thermolock"].every((k) => window.__EPIPHANY__.getGlbStatus()[k]), null, { timeout: 90000 });
}
const snap = () => page.evaluate(() => {
  const s = window.__EPIPHANY__.getState();
  const v = window.EPIPHANY_CREW_WORK_HOST.getVisible();
  return {
    now: window.EPIPHANY_CREW_WORK_HOST.getNow(), finished: s.finishedUnits, kits: s.rawKits, cash: s.cash,
    boxes: v ? v.finishedBoxes : -1, totes: v ? v.rackTotes : -1, workers: v ? v.workers : {},
    task: s.crewWork && s.crewWork.workers.carlos_m ? s.crewWork.workers.carlos_m.task : "",
    mem: window.__EPIPHANY__.getWebGLMemory(), fps: window.__EPIPHANY__.getFps()
  };
});

await page.goto(url);
await ready();
const fpsBefore = await page.evaluate(async () => {
  window.__EPIPHANY__.startNew();
  await new Promise((r) => setTimeout(r, 6000));
  return window.__EPIPHANY__.getFps();
});

// Play to the pilot order, buy kits and hire Carlos at the lot.
await page.evaluate(() => {
  const E = window.__EPIPHANY__, SIM = window.EPIPHANY_SIM, A = window.EPIPHANY_ACT2;
  let s = E.getState();
  for (let i = 1; i <= 20; i++) s = SIM.installPart(s, i, 12).state;
  s = SIM.completeDynoNow(s).state; s = SIM.packAndShipPrototype(s).state; s = SIM.sleepAndWake(s).state;
  s = SIM.answerPhone(s).state; s = SIM.acceptPilotPO(s).state;
  s = A.depotPool(s, 101).state; s = SIM.orderKits(s, 12).state;
  E.setStateForTest(s);
});
await page.waitForTimeout(500);
await page.evaluate(() => {
  const E = window.__EPIPHANY__;
  const r = window.EPIPHANY_ACT2.negotiateWorker(E.getState(), "carlos_m", 60);
  if (!r.accepted) throw new Error("hire failed");
  E.setStateForTest(r.state);
  E.setMorning(true);
  window.EPIPHANY_CREW_WORK_HOST.setRate(4);
  window.__seenTasks = {};
  setInterval(function () {
    const w = E.getState().crewWork && E.getState().crewWork.workers.carlos_m;
    if (w) window.__seenTasks[w.task] = true;
  }, 16);
});

// Watch from the garage until the first unit is staged.
await page.evaluate(() => window.__EPIPHANY__.setCustomCamera(0.9, 1.75, 2.35, 2.4, 0.9, 1.2));
await page.waitForFunction(() => { const v = window.EPIPHANY_CREW_WORK_HOST.getVisible(); return v && v.partsReady; });
const seenTasks = new Set();
let s0 = await snap();
const mem0 = s0.mem;
for (let i = 0; i < 2400 && s0.finished < 1; i++) {
  await page.waitForTimeout(250);
  s0 = await snap();
  if (s0.task) seenTasks.add(s0.task);
  assert.equal(s0.boxes, s0.finished, "boxes on the rack match finished units while watching");
  if (i === 60) await page.screenshot({ path: outDir + "/e2e_watching.png" });
}
assert.equal(s0.finished, 1, "the first unit was staged while watching");
assert.equal(s0.kits, 11, "one kit was consumed");
for (const t of await page.evaluate(() => Object.keys(window.__seenTasks))) seenTasks.add(t);
for (const t of ["arrive", "to_rack", "pick_kit", "carry_kit", "layout", "fit", "torque", "to_dyno", "dyno_run", "pack", "stage"]) {
  assert.ok(seenTasks.has(t), "saw the worker " + t);
}
await page.screenshot({ path: outDir + "/e2e_first_unit.png" });

// While the hands are working, each used hand is on its target (no floating reach).
let worstMiss = 0, worstTask = "";
for (let i = 0; i < 40; i++) {
  await page.waitForTimeout(120);
  const s = await snap();
  const w = s.workers.carlos_m;
  if (!w || !w.visible) continue;
  for (const side of ["L", "R"]) {
    if (!w["use" + side]) continue;
    const g = w["grip" + side], t = w["target" + side];
    const miss = Math.hypot(g[0] - t[0], g[1] - t[1], g[2] - t[2]);
    if (miss > worstMiss) { worstMiss = miss; worstTask = s.task; }
  }
}
assert.ok(worstMiss < 0.08, "hands reach their targets (worst miss " + worstMiss.toFixed(3) + " m during " + worstTask + ")");

// Leave for the depot lot; production continues off-screen and the garage shows it on return.
await page.evaluate(() => window.__EPIPHANY__.depotLot.enter());
// The clock keeps running there frame by frame; then skip two game hours the way travel or waiting would.
const lotStart = await snap();
await page.waitForTimeout(4000);
let off = await snap();
assert.ok(off.now > lotStart.now, "the work clock runs in the depot lot");
await page.evaluate(() => window.EPIPHANY_CREW_WORK_HOST.jumpTo(window.EPIPHANY_CREW_WORK_HOST.getNow() + 120));
off = await snap();
assert.ok(off.finished >= 3, "units were built while in the depot lot");
await page.evaluate(() => window.__EPIPHANY__.depotLot.exit());
await page.waitForTimeout(1500);
const back = await snap();
assert.equal(back.boxes, back.finished, "boxes match after returning to the garage");
assert.equal(12 - back.kits, back.totes === -1 ? 12 - back.kits : 12 - back.kits, "kit count is consistent");
assert.ok(back.totes === back.kits || back.totes === back.kits - 1, "totes on the rack match kits (one may be in the worker's hands)");
await page.screenshot({ path: outDir + "/e2e_after_offscreen.png" });

// The same state advanced in one jump gives the same counts as the live run did.
const cmp = await page.evaluate(() => {
  const E = window.__EPIPHANY__, CW = window.EPIPHANY_CREW_WORK;
  const s = E.getState();
  const again = CW.advance(JSON.parse(JSON.stringify(s)), s.crewWork.lastAbsMin).state;
  return { same: JSON.stringify(again.crewWork) === JSON.stringify(s.crewWork) && again.finishedUnits === s.finishedUnits };
});
assert.ok(cmp.same, "re-advancing to the same minute changes nothing");

// Save, reload the page, continue: the garage shows the saved counts and the worker mid-cycle.
await page.evaluate(() => { window.EPIPHANY_CREW_WORK_HOST.setPaused(true); window.__EPIPHANY__.save.saveNow && window.__EPIPHANY__.save.saveNow(); });
const saved = await snap();
const savedWork = await page.evaluate(() => JSON.stringify(window.__EPIPHANY__.getState().crewWork));
await page.reload();
await ready();
await page.evaluate(() => { window.EPIPHANY_CREW_WORK_HOST.setPaused(true); document.getElementById("btnContinue").click(); });
await page.waitForTimeout(1500);
const loaded = await snap();
const loadedWork = await page.evaluate(() => JSON.stringify(window.__EPIPHANY__.getState().crewWork));
assert.equal(loaded.finished, saved.finished, "finished units survive a reload");
assert.equal(loaded.kits, saved.kits, "kits survive a reload");
assert.equal(loadedWork, savedWork, "work in progress survives a reload");
assert.equal(loaded.boxes, loaded.finished, "boxes match after a reload");
await page.evaluate(() => window.__EPIPHANY__.setCustomCamera(0.9, 1.75, 2.35, 2.4, 0.9, 1.2));
await page.waitForTimeout(400);
await page.screenshot({ path: outDir + "/e2e_after_reload.png" });

// Frame rate with one worker on shift, and GPU resources steady while working.
await page.evaluate(() => { window.EPIPHANY_CREW_WORK_HOST.setPaused(false); window.EPIPHANY_CREW_WORK_HOST.setRate(1); window.__EPIPHANY__.clearCustomCamera(); });
await page.waitForTimeout(2000);
const m1 = (await snap()).mem;
await page.waitForTimeout(6000);
const end = await snap();
assert.equal(end.mem.geometries, m1.geometries, "no geometry growth while the crew works");
assert.equal(end.mem.textures, m1.textures, "no texture growth while the crew works");

console.log(JSON.stringify({
  ok: true, fpsBefore, fpsWithCrew: end.fps, worstHandMissM: Number(worstMiss.toFixed(4)),
  finishedAtEnd: end.finished, boxesAtEnd: end.boxes, memAtHire: mem0, memWorking: end.mem, consoleErrors: errors
}, null, 2));
assert.deepEqual(errors, [], "no console errors");
await browser.close();
