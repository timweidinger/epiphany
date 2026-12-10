// Re-test of the logic rows (L07, L11, L12, L13, L16, L17, L09, ending Start Over) with real clicks and keys.
// BASE sets the server (default 8818), PFX the screenshot prefix.
const P = process.env.PFX || "lg";
const BASE = process.env.BASE || "http://127.0.0.1:8818/";
const st = () => page.evaluate(() => { const s = window.__EPIPHANY__.getState(); return JSON.stringify({ phase: s.phase, day: s.day, tod: s.timeOfDay, n: s.installedParts.length, dyno: s.dyno && s.dyno.completed, phoneStep: s.phoneStep }); });
const sub = () => page.evaluate(() => { const b = document.getElementById("subtitleBar"); return b && !b.classList.contains("hidden") ? document.getElementById("subSpeaker").textContent + ": " + document.getElementById("subText").textContent.slice(0, 160) : ""; });
const txt = id => page.evaluate(id => { const e = document.getElementById(id); return e ? e.innerText.replace(/\n+/g, " / ").slice(0, 400) : null; }, id);
const vis = id => page.evaluate(id => { const e = document.getElementById(id); if (!e) return null; const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== "hidden" && !e.closest(".hidden"); }, id);
const reloadResume = async tag => { const before = await st(); await page.reload({ waitUntil: "load" }); await sleep(3000); await page.click("#btnContinue"); await sleep(3500); const after = await st(); log(tag, "before", before, "after", after, "| sub:", await sub()); await shot(P + "_" + tag); };
await page.addInitScript({ path: "tools/proofs/act1_qa/instr.js" });
await page.goto(BASE, { waitUntil: "load", timeout: 120000 }); await sleep(3000);
// L13: Start Fresh needs a confirmation
const fresh = await page.$("#btnStartFresh");
if (fresh && await fresh.isVisible()) {
  await fresh.click(); await sleep(600);
  log("L13 after one click:", await st(), "| button text:", await txt("btnStartFresh")); await shot(P + "_L13_one_click");
  await sleep(5000); log("L13 after 5 s idle:", await st(), "| button text:", await txt("btnStartFresh"));
  await fresh.click(); await sleep(300); await fresh.click(); await sleep(4000); log("L13 after double click:", await st());
} else { await page.click("#btnStart"); await sleep(4000); }
// L09: F5
await page.keyboard.press("F5"); await sleep(1200); log("L09 F5 -> url", page.url(), "| drawer visible:", await vis("saveCareerDrawer"), await st()); await shot(P + "_L09_f5"); await page.keyboard.press("Escape"); await sleep(500);
// build fast
await page.click("#navBench"); await sleep(1500);
for (let w = 0; w < 60; w++) { const s = JSON.parse(await st()); if (s.n >= 20) break; await page.click("#btnFitPart").catch(() => {}); await sleep(300);
  const tq = await page.evaluate(() => { const e = document.getElementById("torqueVal"); return e && e.offsetParent ? parseFloat(e.textContent) : null; });
  if (tq !== null) { for (let i = 0; i < 800; i++) { const v = await page.evaluate(() => parseFloat(document.getElementById("torqueVal").textContent)); if (v >= 11.6 && v <= 12.4) { await page.keyboard.press("Space"); break; } await sleep(10); } await sleep(1200); } }
log("built", await st());
// L07: dyno duration and curve; L12: reload mid run
await page.click("#navDyno"); await sleep(1500); let t0 = Date.now(); await page.click("#btnRunDyno");
const curve = []; for (let i = 0; i < 6; i++) { await sleep(1500); curve.push([Date.now() - t0, await txt("dynoTemp"), await txt("dynoStroke")]); }
log("L07 curve first 9 s", curve); await shot(P + "_L07_t9s");
await reloadResume("L12_reload_mid_dyno");
log("L12 dyno panel after reload:", await txt("dynoPanel"));
await page.click("#navDyno").catch(() => {}); await sleep(1500); await shot(P + "_L12_dyno_after_reload");
t0 = Date.now(); await page.click("#btnRunDyno"); const curve2 = [];
for (let i = 0; i < 120; i++) { await sleep(1000); const s = JSON.parse(await st()); if (i % 3 === 0) curve2.push([Date.now() - t0, await txt("dynoTemp"), await txt("dynoStroke")]); if (s.phase !== "dyno_running" && i > 2) break; }
log("L07 full run ms", Date.now() - t0, curve2, await st()); await shot(P + "_L07_done");
// L11: after pack the dyno says empty
await page.click("#navShip"); await sleep(1500); await page.click("#shipPanel .btnPrimary"); await sleep(3000); log("packed", await st());
await page.click("#navDyno"); await sleep(1500); log("L11 dyno after pack:", await txt("dynoPanel")); await shot(P + "_L11_dyno_after_pack");
await page.click("#navBench"); await sleep(1500); log("L11 bench after pack:", await txt("benchPanel") || await txt("partSpecCard")); await shot(P + "_L11_bench_after_pack");
// sleep, then L16
await page.click("#navSleep"); await sleep(6000); log("morning", await st(), await sub());
await page.click("#navSleep"); await sleep(1500); log("L16 sleep while ringing:", await st(), "| sub:", await sub(), "| toasts:", (await H.hud()).filter(h => /toast|notice|objText/i.test(h)).slice(0, 4));
await page.click("#navDyno"); await sleep(1500); log("L11 dyno morning:", await txt("dynoPanel")); await shot(P + "_L11_dyno_morning");
// L17: reload mid call
await page.click("#navPhone"); await sleep(1200); await page.click("#btnAnswerPhone"); await sleep(1500); await page.click("#btnNextCallLine"); await sleep(1500); log("mid call", await st());
await reloadResume("L17_reload_mid_call");
log("L17 objective:", await txt("objText"), "| phone panel visible:", await vis("phonePanel"));
await sleep(6000); log("L17 audio since reload (ring bufs):", await page.evaluate(() => JSON.stringify(__qa.audio.slice(-12))));
// finish the call and check the ending's Start Over
await page.click("#navPhone"); await sleep(1200); await page.click("#btnAnswerPhone").catch(() => {}); await sleep(1500);
const vis2 = id => page.evaluate(id => { const b = document.getElementById(id); return !!(b && b.offsetParent !== null && !b.classList.contains("hidden")); }, id);
for (let i = 0; i < 90; i++) { if (await vis2("btnAcceptPO")) break; if (await vis2("btnNextCallLine")) await page.click("#btnNextCallLine"); await sleep(1000); }
await page.click("#btnAcceptPO"); await sleep(3000); log("ending", await st());
await page.click("#btnEndingRestart"); await sleep(1500); log("Ending Start Over after one click:", await st(), await txt("btnEndingRestart")); await sleep(5000); log("after 5 s:", await st()); await page.click("#btnEndingRestart"); await sleep(300); await page.click("#btnEndingRestart").catch(() => {}); await sleep(2000); log("after two clicks:", await st()); await shot(P + "_ending_start_over");
