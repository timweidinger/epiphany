// The pause panel works from the keyboard (epi-controls): pausing focuses Resume, Tab moves through the panel
// (with a focus ring) instead of opening the factory console, Enter resumes, and WASD still resumes walking.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, shot, log):
//   cat vprelude.js $WT/tools/proofs/pause_keyboard.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
const X = (fn, a) => page.evaluate(fn, a);
const where = () => X(() => ({ paused: document.body.classList.contains("fpPaused"), focus: document.activeElement ? document.activeElement.id || document.activeElement.tagName : null,
  console: !document.getElementById("factoryModal").classList.contains("hidden"), locked: !!document.pointerLockElement }));
let fails = 0;
const check = async (label, want) => {
  const w = await where(), ok = Object.keys(want).every(k => w[k] === want[k]);
  if (!ok) fails++;
  log((ok ? "OK   " : "FAIL ") + label + " " + JSON.stringify(w));
};
const pause = async () => { await page.mouse.click(800, 450); await step(20); await X(() => document.exitPointerLock()); await step(20); };
await pause();
await check("paused: Resume has the focus", { paused: true, focus: "fpResume" });
await shot("p_paused_resume_focused");
await page.keyboard.press("Tab"); await step(6);
await check("Tab moves to the next control, no factory console", { paused: true, focus: "fpSave", console: false });
await shot("p_tab_save_focused");
await page.keyboard.press("Shift+Tab"); await step(6);
await check("Shift+Tab back to Resume", { paused: true, focus: "fpResume", console: false });
await page.keyboard.press("Enter"); await step(20);
await check("Enter resumes", { paused: false, console: false });
await pause();
await check("paused again", { paused: true, focus: "fpResume" });
await page.keyboard.press("KeyW"); await step(20);
await check("W resumes walking from the panel", { paused: false });
// The console itself stays shut while the acts are locked (act 1); the press must still go to its handler.
await page.keyboard.press("Tab"); await step(10);
const by = await X(() => window.__EPIPHANY__.keyLog().slice(-1)[0].by);
if (by !== "open factory console") fails++;
log((by === "open factory console" ? "OK   " : "FAIL ") + "walking: Tab goes to the factory console handler, taken by " + by);
log("fails:", fails);
