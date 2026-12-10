// Pass 2: save and reload at every step. Compares state before and after a reload + Resume.
const st=()=>page.evaluate(()=>{const s=window.__EPIPHANY__.getState(); return JSON.stringify({phase:s.phase,day:s.day,tod:s.timeOfDay,n:s.installedParts.length,ex:s.explodedView,torque:s.torqueResults,dynoDone:s.dyno.completed,dynoMounted:s.dyno.mounted,dynoRun:s.dyno.running,temp:s.dyno.tempC,phoneStep:s.phoneStep,cash:s.cash,shipped:s.shipped||s.prototypeShipped||null})});
const reloadResume = async (tag) => { const before = await st(); await page.reload({waitUntil:"load"}); await sleep(2500); const has = await page.$("#btnContinue"); const vis = has && await has.isVisible(); if(!vis){ log(tag, "NO RESUME BUTTON after reload"); return; } await page.click("#btnContinue"); await sleep(3000); const after = await st(); log(tag, before===after ? "state identical" : "STATE DIFF\n  before "+before+"\n  after  "+after); await shot("p2_04_reload_"+tag); };
const tv=()=>page.evaluate(()=>parseFloat(document.getElementById("torqueVal").textContent));
await page.addInitScript({path:"tools/proofs/act1_qa/instr.js"});
if (await page.evaluate(()=>window.__epiphanyPathTracer.isEnabled())) { await page.keyboard.press("p"); await sleep(800); }
await reloadResume("a_8parts");
await page.click("#navBench"); await sleep(1000);
for(let i=0;i<8;i++){ await page.click("#btnFitPart"); await sleep(700); }  // to 16
await page.click("#btnFitPart"); await sleep(300); // torque active for bolt 1
await shot("p2_04_torque_active_before_leave");
await page.keyboard.press("Escape"); await sleep(600); await page.click("#navBench"); await sleep(800); log("torque after leave and return:", await page.evaluate(()=>({box:!document.getElementById("torqueBox").classList.contains("hidden"), btn:document.getElementById("btnFitPart").textContent})));
await reloadResume("b_16parts_midtorque");
await page.click("#navBench"); await sleep(1000);
for (let b=0;b<3;b++){ await page.click("#btnFitPart"); await sleep(200); for(let i=0;i<600;i++){ const v=await tv(); if(v>=11.4&&v<=12.6){ await page.keyboard.press("Space"); break;} await sleep(10);} await sleep(900); }
await page.click("#btnFitPart"); await sleep(1200); log("built", await st());
await reloadResume("c_20parts");
await page.click("#navDyno"); await sleep(1500); await page.click("#btnRunDyno"); await sleep(6000); log("mid dyno", await st());
await reloadResume("d_mid_dyno_run");
log("dyno panel after reload:", await page.evaluate(()=>{ return document.getElementById("btnRunDyno") ? document.getElementById("btnRunDyno").textContent+" disabled="+document.getElementById("btnRunDyno").disabled : "none"}));
