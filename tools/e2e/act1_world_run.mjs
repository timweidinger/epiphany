// Scripted Act 1 run in headless Vulkan Chromium. At every step it compares what the scene actually
// draws (object visibility read from the Three.js scene) with what the game state says should exist.
//
// Usage: node tools/e2e/act1_world_run.mjs [baseUrl] [screenshotDir]
//   baseUrl defaults to http://127.0.0.1:8917/ (serve dist/ there first), screenshotDir is optional.
// Needs Playwright: set PLAYWRIGHT_PATH to its module directory, or have "playwright" resolvable.
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "playwright");

const BASE = process.argv[2] || "http://127.0.0.1:8917/";
const SHOTS = process.argv[3] || "";
const SAVE_KEY = "epiphany_save_v1";
const failures = [];
const consoleErrors = [];
let stepCount = 0;

function expect(cond, step, msg) {
  if (!cond) failures.push(step + ": " + msg);
}

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium",
  headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"]
});
const context = await browser.newContext({ viewport: { width: 1600, height: 900 } });
// Developer override of the act lock: EPIPHANY_DEV_ACTS=5 also runs the Act 2 garage loop.
if (process.env.EPIPHANY_DEV_ACTS) await context.addInitScript((n) => localStorage.setItem("epiphany_dev_acts", n), process.env.EPIPHANY_DEV_ACTS);
// This is the garage-start check: a new game opens in the plant lot unless the prologue switch is "0".
await context.addInitScript((v) => localStorage.setItem("epiphany_dev_prologue", v), process.env.EPIPHANY_DEV_PROLOGUE || "0");
let page = null;
async function openPage() {
  if (page) await page.close();
  page = await context.newPage();
  page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text()); });
  page.on("pageerror", (e) => consoleErrors.push("pageerror: " + e.message));
}
// Plants a raw save. A running session autosaves when its page unloads, so this uses a fresh page that
// has not started a session, then reloads it.
async function bootWithSave(raw) {
  await openPage();
  await boot();
  await page.evaluate(([k, v]) => localStorage.setItem(k, v), [SAVE_KEY, raw]);
  await boot();
}
await openPage();

async function boot() {
  await page.goto(BASE, { waitUntil: "load", timeout: 180000 });
  await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 180000 });
}
async function waitGarage() {
  await page.waitForFunction(() => window.__EPIPHANY__.getWorldProbe().scene.glbGarageLoaded, null, { timeout: 90000 }).catch(() => {});
  // The garage loading screen covers the page until the garage is ready.
  await page.waitForFunction(() => !window.__EPIPHANY__.isGarageReady || window.__EPIPHANY__.isGarageReady() || window.__EPIPHANY__.getState().phase === "title", null, { timeout: 90000 }).catch(() => {});
  await page.waitForTimeout(800);
}
const probe = () => page.evaluate(() => window.__EPIPHANY__.getWorldProbe());
const api = (fn, ...args) => page.evaluate(([f, a]) => window.__EPIPHANY__[f](...a), [fn, args]);

// The core assertion: every state-driven object is drawn exactly where the state says it is.
async function checkWorld(step, want) {
  stepCount++;
  const p = await probe();
  const e = p.expected;
  const s = p.scene;
  expect(p.invariants.length === 0, step, "invariants broken: " + p.invariants.join(" | "));
  expect(s.benchValve === e.benchValve, step, "bench valve drawn=" + s.benchValve + " state=" + e.benchValve);
  expect(s.dynoValve === e.dynoValve, step, "dyno valve drawn=" + s.dynoValve + " state=" + e.dynoValve);
  expect(s.shipBox === (e.shipBox === "open" || e.shipBox === "sealed"), step, "ship box drawn=" + s.shipBox + " state=" + e.shipBox);
  expect(s.shipLid === (e.shipBox === "open" || e.shipBox === "sealed"), step, "ship lid drawn=" + s.shipLid + " state=" + e.shipBox);
  expect(s.shelfShipBox === null || s.shelfShipBox === (e.shipBox === "shelf"), step, "shelf box drawn=" + s.shelfShipBox + " state=" + e.shipBox);
  expect(s.lidClosed === (e.shipBox === "sealed"), step, "lid closed=" + s.lidClosed + " state=" + e.shipBox);
  expect(s.lidOnBox !== false, step, "the closed lid or the tape is drawn away from the box");
  expect(s.shipTape === (e.shipBox === "sealed"), step, "tape drawn=" + s.shipTape + " state=" + e.shipBox);
  if (s.packing) {
    for (const k of Object.keys(s.packing)) {
      const want = e.packing[k] ? (e.shipBox === "gone" ? "hidden" : "seat") : "out";
      expect(s.packing[k] === want, step, k + " drawn " + s.packing[k] + ", state wants " + want);
    }
  }
  expect(s.courierReceipt === e.courierReceipt, step, "receipt drawn=" + s.courierReceipt + " state=" + e.courierReceipt);
  expect(!s.boxValve || e.boxValve, step, "valve drawn in the box but state says " + e.valveAt);
  const drawn = [s.benchValve, s.dynoValve, s.boxValve].filter(Boolean).length;
  expect(drawn <= 1, step, "valve drawn in " + drawn + " places");
  for (let i = 1; i <= 20; i++) {
    if (s.parts[i] === "missing") continue;
    expect(s.parts[i] === e.parts[i], step, "part " + i + " drawn=" + s.parts[i] + " state=" + e.parts[i]);
  }
  expect(p.ui.objective === p.ui.expectedObjective, step, "objective text differs from state: " + p.ui.objective + " / " + p.ui.expectedObjective);
  expect(p.ui.hudDay === "Day " + p.hud.clock.day && p.ui.hudTime === p.hud.clock.timeLabel, step, "HUD clock differs from state: " + p.ui.hudDay + " " + p.ui.hudTime);
  for (const k of Object.keys(want || {})) {
    const got = k in e ? e[k] : p.state;
    expect(JSON.stringify(got) === JSON.stringify(want[k]), step, k + " expected " + JSON.stringify(want[k]) + " got " + JSON.stringify(got));
  }
  return p;
}
async function shot(name) {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.evaluate(() => window.__EPIPHANY__.setCameraMode("ship"));
  await page.waitForTimeout(1600);
  await page.screenshot({ path: path.join(SHOTS, name + ".png"), timeout: 180000 });
  await page.evaluate(() => window.__EPIPHANY__.setCameraMode("fp"));
}
const state = () => page.evaluate(() => JSON.parse(JSON.stringify(window.__EPIPHANY__.getState())));

// ---- Fresh run ----
await boot();
await page.evaluate((k) => localStorage.removeItem(k), SAVE_KEY);
await boot();
await api("startNew");
await waitGarage();
await checkWorld("fresh garage", { prototypeStage: "parts_on_bench", shipBox: "open", valveAt: "bench" });

// ---- Assemble all 20 parts ----
for (let i = 1; i <= 20; i++) {
  await api("assemblePart", i, 12.0);
  await page.waitForTimeout(60);
  if (i === 1 || i === 10 || i === 20) await checkWorld("after part " + i, { prototypeStage: i < 20 ? "assembling" : "assembled" });
}
expect((await state()).installedParts.length === 20, "assembly", "20 parts must be installed");

// ---- Dyno ----
await api("setCameraMode", "dyno");
await checkWorld("mounted on dyno", { prototypeStage: "on_dyno", valveAt: "dyno" });
await api("completeDyno");
await checkWorld("dyno passed", { prototypeStage: "tested", valveAt: "dyno" });
await api("setCameraMode", "workbench");
await checkWorld("inspect on bench after test", { valveAt: "bench" });
await api("setCameraMode", "fp");
await checkWorld("back on dyno", { valveAt: "dyno", shipBox: "open" });
await shot("bench_1_before_shipping");

// ---- Pack ----
await api("setCameraMode", "ship");
const packClickedAt = Date.now();
await page.click("#btnPackShip");
// The lid closes over 0.8 s of real time. Right after the click it must be drawn open, never shut.
const lidFirst = (await probe()).scene.lidClosed;
expect(!(lidFirst && Date.now() - packClickedAt < 700), "packed", "lid drawn shut before its close animation ran");
// Headless Chromium can stop delivering animation frames while idle; a screenshot forces one. Wait on the
// clock, not a count of tries, so a slow machine cannot end the wait early.
const lidWaitStart = Date.now();
while (Date.now() - lidWaitStart < 60000 && !(await probe()).scene.lidClosed) {
  await page.screenshot({ timeout: 180000 });
  await page.waitForTimeout(100);
}
let p = await checkWorld("packed", { prototypeStage: "packed", valveAt: "box", shipBox: "sealed", courierReceipt: false });
expect(p.ui.packDisabled === true, "packed", "pack button must be disabled after packing");
expect(p.hud.inTransit.length === 1 && p.hud.inTransit[0].status === "awaiting_pickup", "packed", "prototype must be listed as awaiting pickup");
const dayPacked = (await state()).day;
await api("packAndShip");
expect((await state()).shipments.length === 1, "packed", "packing twice must not create a second shipment");
await shot("bench_2_after_shipping");

// ---- Sleep: courier collects overnight, delivered next morning ----
await api("sleepInstant");
await page.waitForTimeout(500);
p = await checkWorld("next morning", { prototypeStage: "delivered", valveAt: "gone", shipBox: "gone", courierReceipt: true, phoneRinging: true });
expect((await state()).day === dayPacked + 1, "next morning", "exactly one day must pass");
await shot("bench_3_next_morning");

// ---- Phone call and pilot PO ----
await api("setCameraMode", "phone");
// The call waits for each spoken line to end before Continue works. Voice timing runs on game time, which only
// advances with animation frames, so force frames while waiting.
async function clickWhenEnabled(sel) {
  const t0 = Date.now();
  while (Date.now() - t0 < 120000 && !(await page.isEnabled(sel))) await page.screenshot({ timeout: 180000 });
  await page.click(sel);
}
await clickWhenEnabled("#btnAnswerPhone");
await clickWhenEnabled("#btnNextCallLine");
await clickWhenEnabled("#btnNextCallLine");
await clickWhenEnabled("#btnAcceptPO");
await page.waitForTimeout(300);
const locked = await page.evaluate(() => document.body.classList.contains("actsLocked"));
if (locked) {
  // ---- Act lock: Act 1 ends here, and no route leads further ----
  p = await checkWorld("act 1 complete", { shipBox: "gone", valveAt: "gone" });
  expect((await state()).phase === "act1_complete", "act 1 complete", "signing the order must end Act 1");
  expect(await page.evaluate(() => { const c = document.getElementById("act1Ending"); return !!c && !c.classList.contains("hidden") && /Act 1 Complete/.test(c.textContent) && /Act 2 is in production/.test(c.textContent); }), "act 1 complete", "the ending card must show");
  await shot("ending_1_act1_complete_card");
  await page.click("#btnEndingStay");
  const hiddenIds = await page.evaluate(() => ["navConsole", "navAct2", "navFactoryFloor", "act2PilotBanner", "act2Modal", "factoryModal"].filter((id) => { const el = document.getElementById(id); return el && getComputedStyle(el).display !== "none"; }));
  expect(hiddenIds.length === 0, "lock", "still visible: " + hiddenIds.join(", "));
  await page.keyboard.press("Tab");
  await page.evaluate(() => { const E = window.__EPIPHANY__; E.openConsole("ops"); E.openAct2("lot"); E.depotLot.enter(); E.pitchRoom.enter(); E.factory.enter(); });
  await page.waitForTimeout(300);
  const leaks = await page.evaluate(() => { const E = window.__EPIPHANY__; const vis = (id) => { const el = document.getElementById(id); return !!el && getComputedStyle(el).display !== "none"; }; return { console: vis("factoryModal"), act2: vis("act2Modal"), depot: E.depotLot.isActive(), pitch: E.pitchRoom.isActive(), factory: E.factory.isActive() }; });
  expect(!leaks.console && !leaks.act2 && !leaks.depot && !leaks.pitch && !leaks.factory, "lock", "a locked act opened: " + JSON.stringify(leaks));
  const pageText = await page.evaluate(() => document.getElementById("hud").innerText);
  expect(!/Act 2|Act 3|Factory|Depot|Pitch/i.test(pageText), "lock", "the HUD mentions a locked act: " + pageText.replace(/\s+/g, " ").slice(0, 300));
  expect(await page.evaluate(() => getComputedStyle(document.getElementById("fpAct1Summary")).display !== "none"), "lock", "the Act 1 summary must stay reachable from the pause sheet");
  await api("sleepInstant");
  await page.waitForTimeout(400);
  p = await checkWorld("a night after the ending", { shipBox: "gone", valveAt: "gone", courierReceipt: true });
  expect(p.hud.deadlines.length === 0, "a night after the ending", "no deadline may run behind the lock");
  await shot("ending_2_garage_after_ending");
} else {
p = await checkWorld("pilot PO signed", { shipBox: "gone", valveAt: "gone" });
expect(p.hud.deadlines.length === 1 && p.hud.deadlines[0].daysLeft === 5, "pilot PO signed", "deadline must show 5 days left");
expect(/0\/12/.test(p.hud.objective.text) && /5 days/.test(p.hud.objective.text), "pilot PO signed", "objective must show 0/12 and the countdown: " + p.hud.objective.text);

// ---- Another night: the box must stay gone and the countdown must move ----
await api("sleepInstant");
await page.waitForTimeout(400);
p = await checkWorld("day after", { shipBox: "gone", valveAt: "gone", courierReceipt: true });
expect(p.hud.deadlines[0].daysLeft === 4, "day after", "countdown must drop to 4, got " + p.hud.deadlines[0].daysLeft);
await api("setCameraMode", "workbench");
await checkWorld("workbench after shipping", { benchValve: false });
await api("setCameraMode", "fp");

// ---- Act 2 garage loop: kits, a hired helper, one crew shift per day, shipping, counters ----
const crewShown = async () => {
  const g = await page.evaluate(() => window.__EPIPHANY__.findObjects("^act2_crew_props$"));
  return g.length && g[0].shown ? g[0].children.length : 0;
};
expect((await crewShown()) === 0, "act 2", "no crew stations before anyone is hired");
await page.evaluate(() => {
  const E = window.__EPIPHANY__;
  let s = window.EPIPHANY_SIM.orderKits(E.getState(), 12).state;
  s = window.EPIPHANY_ACT2.negotiateWorker(window.EPIPHANY_ACT2.depotPool(s, 7).state, "carlos_m", 29).state;
  E.setStateForTest(s);
});
p = await checkWorld("helper hired");
let st = await state();
expect(st.act2.crew.length === 1 && (await crewShown()) === 1, "helper hired", "one hired helper must mean one station in the garage");
await api("openAct2", "floor");
await page.click('[data-a2act="run_shift"]');
await page.waitForTimeout(300);
st = await state();
const builtByCrew = st.finishedUnits;
expect(builtByCrew > 0 && st.totalBuilt === builtByCrew, "crew shift", "the shift must build units into stock");
expect(st.rawKits + st.totalBuilt + st.totalScrap === 12, "crew shift", "kits must convert to units or scrap");
expect(await page.evaluate(() => document.querySelector('[data-a2act="run_shift"]').disabled), "crew shift", "a second shift on the same day must be disabled");
await api("closeAct2");
await api("openConsole", "ops");
expect(await page.evaluate(() => /Shipped: 0 \/ 12 units/.test(document.getElementById("factoryModal").textContent)), "console", "console must show 0 / 12 before shipping");
await page.click('[data-act="ship_all"]');
await page.waitForTimeout(300);
st = await state();
expect(st.finishedUnits === 0 && st.activeContract.shipped === builtByCrew && st.totalShipped === builtByCrew, "ship units", "shipped units must leave stock and count on the order");
expect(await page.evaluate((n) => new RegExp("Shipped: " + n + " \\/ 12 units").test(document.getElementById("factoryModal").textContent), builtByCrew), "ship units", "console counter must follow the order");
expect(await page.evaluate(() => document.querySelector('[data-act="ship_all"]').disabled), "ship units", "ship button must be disabled with no stock");
await api("closeConsole");
p = await checkWorld("units shipped");
expect(p.hud.objective.text.includes(builtByCrew + "/12"), "units shipped", "objective must show " + builtByCrew + "/12: " + p.hud.objective.text);
expect(p.hud.inTransit.some((x) => x.kind === "units" && x.status === "in_transit" && x.qty === builtByCrew), "units shipped", "the batch must be listed in transit");
await api("sleepInstant");
await page.waitForTimeout(400);
p = await checkWorld("units delivered");
expect(p.hud.inTransit.some((x) => x.kind === "units" && x.status === "delivered"), "units delivered", "the batch must arrive the next morning");
expect((await crewShown()) === 1, "units delivered", "the hired helper is still at the station the next day");

}

// ---- Save, reload the page, resume ----
await page.evaluate(() => window.__EPIPHANY__.save.saveNow());
const before = await state();
await boot();
await page.evaluate(() => window.__EPIPHANY__.save.resumeSaved());
await waitGarage();
p = await checkWorld("after reload", { shipBox: "gone", valveAt: "gone", courierReceipt: true });
const after = await state();
expect(after.day === before.day && after.clockMin === before.clockMin, "after reload", "game clock must not move while the game is closed");
expect(p.recap && p.recap.lines.length >= 2, "after reload", "a recap must be shown");
await shot("bench_4_after_reload");

// ---- A version 1 save from before this fix: shipped long ago, box must not come back ----
const legacySim = Object.assign({}, before, { version: 1, packedPrototype: true, shippedPrototype: true, phase: "manufacturing", stage: 2, rawKits: 5,
  activeContract: { id: "meridian_pilot_12", customer: "Meridian Auto (Detroit)", title: "Meridian Auto Cold-Box Pilot PO", qty: 12, shipped: 0, unitPrice: 145, netDays: 30, acceptedDay: 2, dueDay: 7, reputationReward: 18 } });
delete legacySim.pilotOrder; delete legacySim.lockedProgress;
delete legacySim.shipments;
delete legacySim.clockMin;
delete legacySim.oemSupply; delete legacySim.orgHiring; delete legacySim.plantsNetwork;
await bootWithSave(JSON.stringify({ version: 1, format: "epiphany_campaign_v1", savedAt: "2026-12-09T10:00:00.000Z", activeScene: "garage", sim: legacySim }).replace('"activeScene":"garage"', '"activeScene":"factory"'));
expect((await page.evaluate((k) => JSON.parse(localStorage.getItem(k)).version, SAVE_KEY)) === 1, "migrated version 1 save", "the planted save must still be version 1 before resume");
await page.evaluate(() => window.__EPIPHANY__.save.resumeSaved());
await waitGarage();
await checkWorld("migrated version 1 save", { shipBox: "gone", valveAt: "gone", courierReceipt: true });
if (locked) {
  expect((await state()).phase === "act1_complete", "migrated version 1 save", "a save from a later act must load as a finished Act 1");
  expect(await page.evaluate(() => !window.__EPIPHANY__.factory.isActive() && !window.__EPIPHANY__.depotLot.isActive()), "migrated version 1 save", "it must load into the garage");
  // Mouse look holds the pointer after a resume; a player presses Esc to free the cursor before using the bar.
  await page.evaluate(() => { if (document.pointerLockElement) document.exitPointerLock(); });
  // In Act 1 the summary lives in the pause sheet (Esc on desktop, the menu button on touch).
  await page.evaluate(() => window.EPIPHANY_FP_SETTINGS.open());
  await page.click("#fpAct1Summary");
  expect(await page.evaluate(() => !document.getElementById("act1Ending").classList.contains("hidden")), "migrated version 1 save", "the ending must be available");
  await page.click("#btnEndingRestart");
  expect((await page.textContent("#btnEndingRestart")) === "Erase This Run? Click Again", "start over", "Start Over must ask for a second click");
  expect((await state()).phase === "act1_complete", "start over", "one click must not erase the run");
  await page.click("#btnEndingRestart");
  await page.waitForTimeout(400);
  const fresh = await state();
  expect(fresh.phase === "explore_garage" && fresh.installedParts.length === 0 && fresh.day === 1, "start over", "Start Over must begin a new Act 1");
  await checkWorld("start over", { prototypeStage: "parts_on_bench", shipBox: "open", courierReceipt: false });
}
await shot("bench_5_migrated_v1_save");

// ---- A corrupt save must not crash the title screen ----
await bootWithSave("{broken");
expect(await page.evaluate(() => window.__EPIPHANY__.save.getSavedPreview()) === null, "corrupt save", "corrupt save must be ignored");
await page.evaluate((k) => localStorage.removeItem(k), SAVE_KEY);

await browser.close();

for (const e of consoleErrors) failures.push("console error: " + e);
console.log(JSON.stringify({ steps: stepCount, failures: failures, consoleErrors: consoleErrors.length }, null, 2));
process.exit(failures.length ? 1 : 0);
