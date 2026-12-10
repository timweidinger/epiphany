// Sitting in the garage car's driver seat from epi-garage's real nodes (epi-controls): sitIn(car_seat_eye_fl,
// car_stand_fl) puts the eye in the seat facing forward, the arrows look around, and W steps out to the stand spot.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, shot, log):
//   cat vprelude.js $WT/tools/proofs/car_seat_real_nodes.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
const X = (fn, a) => page.evaluate(fn, a);
let fails = 0;
const ok = (label, cond, data) => { if (!cond) fails++; log((cond ? "OK   " : "FAIL ") + label + " " + JSON.stringify(data)); };
const nodes = await X(() => { const s = window.__EPIPHANY__.getView().scene, out = {};
  for (const n of ["car_seat_eye_fl", "car_stand_fl", "car_door_handle_inner_fl"]) { const o = s.getObjectByName(n); out[n] = o ? o.getWorldPosition(new window.THREE.Vector3()).toArray().map(v => +v.toFixed(2)) : null; }
  return out; });
ok("seat nodes present", nodes.car_seat_eye_fl && nodes.car_stand_fl, nodes);
await page.mouse.click(800, 450); await step(20);
const sat = await X(() => { const E = window.__EPIPHANY__, s = E.getView().scene; return E.fp.sitIn(s.getObjectByName("car_seat_eye_fl"), s.getObjectByName("car_stand_fl"), { instant: true }); });
await step(30);
const seat = await X(() => ({ seat: window.__EPIPHANY__.fp.getSeat(), focused: window.__EPIPHANY__.fp.isFocused(), eye: window.__EPIPHANY__.getView().camera.getWorldPosition(new window.THREE.Vector3()).toArray().map(v => +v.toFixed(2)) }));
ok("seated at the driver seat eye", sat && seat.focused && seat.seat && Math.hypot(seat.eye[0] - nodes.car_seat_eye_fl[0], seat.eye[2] - nodes.car_seat_eye_fl[2]) < 0.05, seat);
await shot("s_seated_forward");
await page.keyboard.down("ArrowLeft"); await step(40); await page.keyboard.up("ArrowLeft"); await step(10);
await shot("s_seated_look_left");
const looked = await X(() => window.__EPIPHANY__.fp.isFocused());
ok("arrow look keeps the seat", looked, { focused: looked });
await page.keyboard.down("KeyW"); await step(30); await page.keyboard.up("KeyW"); await step(30);
const out = await X(() => ({ focused: window.__EPIPHANY__.fp.isFocused(), seat: window.__EPIPHANY__.fp.getSeat(), pos: window.__EPIPHANY__.getView().camera.getWorldPosition(new window.THREE.Vector3()).toArray().map(v => +v.toFixed(2)) }));
ok("W steps out beside the car", !out.focused && !out.seat && Math.hypot(out.pos[0] - nodes.car_stand_fl[0], out.pos[2] - nodes.car_stand_fl[2]) < 0.6, out);
await shot("s_stepped_out");
log("fails:", fails);
