// Esc leaves the innermost layer only (epi-controls). One press: a part in hand is set down; then the station or
// close-up closes; only in first-person walking does Esc pause. The browser's own pointer-lock release (what a
// real Esc under the lock does; headless Chromium needs document.exitPointerLock) never also pauses.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, setView, shot, log):
//   cat vprelude.js $WT/tools/proofs/esc_layers.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
const X = (fn, a) => page.evaluate(fn, a);
const where = () => X(() => {
  const E = window.__EPIPHANY__, hs = E.handsOn.state();
  return { mode: E.getCameraMode(), paused: document.body.classList.contains("fpPaused"), sheet: !!(window.EPIPHANY_FP_SETTINGS && window.EPIPHANY_FP_SETTINGS.isOpen()),
    closeUp: E.fp.isFocused(), held: hs ? hs.held : null, locked: !!document.pointerLockElement };
});
let fails = 0;
const check = async (label, want) => {
  const w = await where(), ok = Object.keys(want).every(k => w[k] === want[k]);
  if (!ok) fails++;
  log((ok ? "OK   " : "FAIL ") + label + " " + JSON.stringify(w));
};
const esc = async () => { await page.keyboard.press("Escape"); await step(20); };
const releaseLock = async () => { await X(() => document.exitPointerLock()); await step(20); };
// 1. Bench, nothing in hand: one Esc returns to walking, not paused.
await X(() => window.__EPIPHANY__.setCameraMode("workbench")); await step(80);
await check("bench open", { mode: "workbench", paused: false });
await esc();
await check("bench, Esc with nothing in hand: back to walking, no pause sheet", { mode: "fp", paused: false, sheet: false });
await shot("e_bench_esc");
// 3. Dyno with look-around under the lock: the browser's release only frees the mouse; Esc then leaves.
await X(() => window.__EPIPHANY__.setCameraMode("dyno")); await step(60);
await page.mouse.click(800, 450); await step(20);
await releaseLock();
await check("dyno, lock released: still at the dyno", { mode: "dyno", paused: false });
await esc();
await check("dyno, Esc: back to walking, no pause sheet", { mode: "fp", paused: false, sheet: false });
await shot("e_dyno_esc");
// 4. A close-up under the lock: the browser's release leaves the close-up only.
await page.mouse.click(800, 450); await step(20);
await setView(0.95, 0.35, 0.32, -0.1); await step(5);
log("enter engine_bay:", await X(() => window.__EPIPHANY__.enterCarSpot("engine_bay")));
await step(60);
await check("engine bay close-up", { closeUp: true });
await releaseLock();
await check("engine bay, lock released: left the close-up, no pause sheet", { closeUp: false, paused: false, sheet: false });
// 5. Walking: Esc still pauses, under the lock and in keyboard play.
await page.mouse.click(800, 450); await step(20);
await releaseLock();
await check("walking, lock released: paused", { mode: "fp", paused: true });
await page.keyboard.press("KeyW"); await step(20);
await check("keyboard resume", { paused: false });
await esc();
// The pause sheet is shown by body.fpPaused; the settings sheet's isOpen() only reports its separate opening.
await check("walking in keyboard play, Esc: paused (pause sheet shown)", { paused: true });
await shot("e_walking_paused");
// 6. One press, one handler: a listener outside the dispatcher records every press it receives. A press the
// dispatcher took (keyLog "by" names a handler) must never reach it.
await X(() => { window.__outside = []; window.addEventListener("keydown", e => window.__outside.push(e.code)); });
const pressIn = async (label, setup, keys) => {
  if (setup) await setup();
  for (const k of keys) {
    await X(() => { window.__outside.length = 0; });
    await page.keyboard.press(k); await step(6);
    const r = await X(() => ({ by: window.__EPIPHANY__.keyLog().slice(-1)[0], outside: window.__outside.slice() }));
    const taken = r.by && r.by.by && r.by.by !== "pass";
    const ok = !(taken && r.outside.length);
    if (!ok) fails++;
    log((ok ? "OK   " : "FAIL ") + label + " " + k + ": taken by " + (r.by ? r.by.by : "?") + ", reached outside listener: " + (r.outside.length ? "yes" : "no"));
  }
};
await page.keyboard.press("KeyW"); await step(10);
await pressIn("walking", null, ["KeyE", "KeyC", "KeyC", "KeyX", "Equal", "Tab", "Tab"]);
await pressIn("bench", async () => { await X(() => window.__EPIPHANY__.setCameraMode("workbench")); await step(60); }, ["KeyX", "KeyX", "KeyR", "Space", "Equal", "Minus", "Escape"]);
await pressIn("dyno", async () => { await X(() => window.__EPIPHANY__.setCameraMode("dyno")); await step(60); }, ["ArrowLeft", "Escape"]);
await pressIn("close-up", async () => { await setView(0.95, 0.35, 0.32, -0.1); await step(5); await X(() => window.__EPIPHANY__.enterCarSpot("engine_bay")); await step(60); }, ["ArrowLeft", "Equal", "Escape"]);
// 2. Bench with a part in hand: the first Esc sets the part down and stays at the bench; the second leaves.
await X(() => { if (document.pointerLockElement) document.exitPointerLock(); window.__EPIPHANY__.setCameraMode("workbench"); }); await step(80);
const c = await X(() => { const E = window.__EPIPHANY__, p = E.handsOn.partCenter(1); return p ? E.handsOn.screenOf(p[0], p[1], p[2]) : null; });
await page.mouse.move(c.x, c.y); await step(4); await page.mouse.down(); await step(6); await page.mouse.move(c.x + 30, c.y - 20, { steps: 4 }); await step(6);
const heldNow = await X(() => !!window.__EPIPHANY__.handsOn.state().held);
if (!heldNow) fails++;
log((heldNow ? "OK   " : "FAIL ") + "bench, part picked up " + JSON.stringify(await where()));
await shot("e_bench_holding");
await esc();
await check("bench, Esc with a part in hand: part set down, still at the bench", { mode: "workbench", paused: false, held: null });
await shot("e_bench_held_esc");
await page.mouse.up(); await step(5);
await esc();
await check("bench, second Esc: back to walking, no pause sheet", { mode: "fp", paused: false, sheet: false });
// The bench's keyboard hand takes Tab and the arrows there; nothing else sees them.
await pressIn("hands-on bench", async () => { await X(() => window.__EPIPHANY__.setCameraMode("workbench")); await step(60); }, ["Tab", "ArrowLeft", "KeyX", "Escape"]);
log("fails:", fails);
