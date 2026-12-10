// Regression playthrough of Act 1 with real clicks and keys. PFX sets the screenshot prefix (for example r2).
const P = process.env.PFX || "r";
const st=()=>page.evaluate(()=>{const s=window.__EPIPHANY__.getState(); return JSON.stringify({phase:s.phase,day:s.day,tod:s.timeOfDay,n:s.installedParts.length,dyno:s.dyno&&s.dyno.completed,cash:s.cash})});
const sub=()=>page.evaluate(()=>{const b=document.getElementById("subtitleBar"); return b&&!b.classList.contains("hidden") ? document.getElementById("subSpeaker").textContent+": "+document.getElementById("subText").textContent.slice(0,110) : ""});
const tv=()=>page.evaluate(()=>parseFloat(document.getElementById("torqueVal").textContent));
const now=()=>page.evaluate(()=>Math.round(performance.now()-__qa.t0));
const hudLean=async()=>(await H.hud()).filter(h=>!/span\.lbl|journeyArrow/.test(h));
await page.addInitScript({path:"tools/proofs/act1_qa/instr.js"});
await page.goto((process.env.QA_URL || "http://127.0.0.1:8817/"),{waitUntil:"load"}); await sleep(3000);
await shot(P+"_00_title"); log("TITLE", await hudLean());
let dialogs=[]; page.on("dialog", async d=>{ dialogs.push(d.type()+": "+d.message()); await d.accept(); });
const fresh = await page.$("#btnStartFresh"); if (fresh && await fresh.isVisible()) { await fresh.click(); await sleep(800); const c=(await H.hud()).filter(h=>/confirm|erase|sure|overwrite/i.test(h)); log("START FRESH: dialogs", dialogs, "inline confirm", c); await shot(P+"_00_startfresh"); const yes = await page.$("#btnConfirmFresh, #btnStartFreshConfirm, [data-confirm-fresh]"); if (yes && await yes.isVisible()) await yes.click(); else if (await page.evaluate(()=>window.__EPIPHANY__.getState().phase==="title")) { const b=await page.$$("button"); for (const x of b){ const t=(await x.textContent()).trim(); if(/erase|yes|confirm|start over|start fresh/i.test(t) && await x.isVisible() && (await x.getAttribute("id"))!=="btnStartFresh"){ log("clicking confirm:", t); await x.click(); break; } } } }
else await page.click("#btnStart");
await sleep(4000); await shot(P+"_01_spawn"); const hud=await hudLean(); log("SPAWN HUD count", hud.length, hud);
log("phase", await st());
await sleep(28000); log("INTRO subs", JSON.stringify(await page.evaluate(()=>__qa.subs)), "audio", JSON.stringify(await page.evaluate(()=>__qa.audio)));
// locked-act routes
for (const k of ["Tab"]) { await page.keyboard.press(k); await sleep(700); log("TAB opens console?", await page.evaluate(()=>!document.getElementById("factoryModal").classList.contains("hidden")), await sub()); await page.keyboard.press("Escape"); }
await page.keyboard.press("p"); await sleep(1200); log("P path tracer on?", await page.evaluate(()=>window.__epiphanyPathTracer&&window.__epiphanyPathTracer.isEnabled())); if (await page.evaluate(()=>window.__epiphanyPathTracer&&window.__epiphanyPathTracer.isEnabled())) await page.keyboard.press("p");
