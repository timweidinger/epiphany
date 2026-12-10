// Station panels from the keyboard (epi-controls): at the dyno, shipping box and phone, Tab and Shift+Tab step
// through the panel's visible buttons (actions first, Back last, wrapping) with a focus ring, Enter clicks the
// focused one, and Tab never reaches the factory console there. In act 1 a keyboard player sees only the buttons
// without a key (the rest are key hints), so the expected order is read from what is visible.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, shot, log):
//   cat vprelude.js $WT/tools/proofs/station_tab.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
const X = (fn, a) => page.evaluate(fn, a);
let fails = 0;
const ok = (label, cond, data) => { if (!cond) fails++; log((cond ? "OK   " : "FAIL ") + label + " " + JSON.stringify(data)); };
const focus = () => X(() => document.activeElement ? document.activeElement.id || document.activeElement.tagName : null);
const press = async (k) => { await page.keyboard.press(k); await step(8); };
const lastBy = () => X(() => window.__EPIPHANY__.keyLog().slice(-1)[0].by);
// Second pass: the later-game layout (acts unlocked), where the panels show their button rows.
for (const [mode, panel, unlocked] of [["dyno", "dynoPanel"], ["ship", "shipPanel"], ["phone", "phonePanel"], ["dyno", "dynoPanel", 1], ["phone", "phonePanel", 1]]) {
  if (unlocked) await X(() => document.body.classList.remove("actsLocked"));
  await X((m) => window.__EPIPHANY__.setCameraMode(m), mode); await step(60);
  // Later in the game Run is enabled and Move to Shipping Box shows; make the dyno look like that to test a full row.
  if (unlocked && mode === "dyno") { await X(() => { document.getElementById("btnRunDyno").disabled = false; document.getElementById("btnGoPack").classList.remove("hidden"); }); await step(5); }
  const btns = await X((id) => Array.from(document.getElementById(id).querySelectorAll("button")).filter(b => !b.disabled && b.offsetParent !== null).map(b => b.id), panel);
  const order = btns.filter(id => id.indexOf("btnClose") !== 0).concat(btns.filter(id => id.indexOf("btnClose") === 0));
  log((unlocked ? "unlocked " : "") + mode + " visible buttons, expected order:", JSON.stringify(order));
  const seen = [];
  for (let i = 0; i < order.length + 1; i++) { await press("Tab"); seen.push(await focus()); }
  ok(mode + ": Tab steps through them and wraps, taken by the station panel", JSON.stringify(seen) === JSON.stringify(order.length ? order.concat(order[0]) : ["BODY"]) && await lastBy() === "station panel" && await X(() => document.getElementById("factoryModal").classList.contains("hidden")), { seen });
  if (order.length > 1) {
    await press("Shift+Tab");
    ok(mode + ": Shift+Tab steps back", await focus() === order[order.length - 1], { focus: await focus() });
    await press("Tab");
  }
  if (order.length) {
    await shot("t_" + (unlocked ? "unlocked_" : "") + mode + "_focused");
    if (unlocked && mode === "dyno") await press("Shift+Tab"); // press Back, not Run, so nothing runs
    const target = await focus();
    await X((id) => { window.__clicked = null; document.getElementById(id).addEventListener("click", () => { window.__clicked = id; }, { once: true, capture: true }); }, target);
    await press("Enter"); await step(20);
    ok(mode + ": Enter clicks the focused button", await X(() => window.__clicked) === target, { target, clicked: await X(() => window.__clicked) });
  }
  await X(() => window.__EPIPHANY__.setCameraMode("fp")); await step(30);
}
log("fails:", fails);
