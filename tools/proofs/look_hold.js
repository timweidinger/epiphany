// Holding the look still during a drag in a close-up (epi-controls, for epi-story's hold-and-drag tools):
// FP.setLookConsumer(fn) gets every look motion first (mouse, arrows, touch); while fn returns true the view does
// not turn and the pointer stays locked. Clearing it (setLookConsumer(null)) gives the look back. Also shows the
// engine_bay_left spot.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, setView, shot, log):
//   cat vprelude.js $WT/tools/proofs/look_hold.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
const X = (fn, a) => page.evaluate(fn, a);
let fails = 0;
const ok = (label, cond, data) => { if (!cond) fails++; log((cond ? "OK   " : "FAIL ") + label + " " + JSON.stringify(data)); };
const dir = () => X(() => window.__EPIPHANY__.getView().camera.getWorldDirection(new window.THREE.Vector3()).toArray().map(v => +v.toFixed(4)));
const moved = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const drag = async (dx, dy, n) => { for (let i = 0; i < n; i++) { await X(([dx, dy]) => document.dispatchEvent(new MouseEvent("mousemove", { movementX: dx, movementY: dy })), [dx, dy]); await step(1); } await step(10); };
await page.mouse.click(800, 450); await step(20);
await setView(0.95, 0.35, 0.32, -0.1); await step(5);
log("enter engine_bay:", await X(() => window.__EPIPHANY__.enterCarSpot("engine_bay")));
await step(60);
await drag(5, 0, 2); // the first motion after the lock is skipped; spend it
const d0 = await dir();
await X(() => { window.__drag = { x: 0, y: 0 }; window.__EPIPHANY__.fp.setLookConsumer((dx, dy) => { window.__drag.x += dx; window.__drag.y += dy; return true; }); });
await drag(30, 10, 12);
const d1 = await dir(), got = await X(() => window.__drag);
ok("held: the mouse drag reaches the consumer", got.x >= 300, got);
ok("held: the view stays put", moved(d0, d1) < 0.002, { before: d0, after: d1 });
await page.keyboard.down("ArrowLeft"); await step(30); await page.keyboard.up("ArrowLeft"); await step(10);
ok("held: the arrows do not turn it either", moved(d0, await dir()) < 0.002, {});
const st = await X(() => ({ locked: !!document.pointerLockElement, closeUp: window.__EPIPHANY__.fp.isFocused() }));
ok("held: still locked and still in the close-up", st.locked && st.closeUp, st);
await X(() => window.__EPIPHANY__.fp.setLookConsumer(null));
await drag(30, 0, 12);
const d2 = await dir();
ok("released: the same drag turns the view again", moved(d1, d2) > 0.05, { after: d2 });
await X(() => window.__EPIPHANY__.fp.exitFocus()); await step(30);
await setView(-0.6, -1.4, -1.2, -0.1); await step(5);
log("enter engine_bay_left:", await X(() => window.__EPIPHANY__.enterCarSpot("engine_bay_left")));
await step(60);
ok("engine_bay_left entered", await X(() => window.__EPIPHANY__.fp.isFocused()), {});
await shot("h_engine_bay_left");
log("fails:", fails);
