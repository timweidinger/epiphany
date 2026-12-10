// Regression part 3: sleep, morning world state, call, ending. Continues from a packed box.
const P = process.env.PFX || "r";
const st=()=>page.evaluate(()=>{const s=window.__EPIPHANY__.getState(); return JSON.stringify({phase:s.phase,day:s.day,tod:s.timeOfDay,n:s.installedParts.length,cash:s.cash,acts:s.actsUnlocked})});
const sub=()=>page.evaluate(()=>{const b=document.getElementById("subtitleBar"); return b&&!b.classList.contains("hidden") ? document.getElementById("subSpeaker").textContent+": "+document.getElementById("subText").textContent.slice(0,200) : ""});
const hudLean=async()=>(await H.hud()).filter(h=>!/span\.lbl|journeyArrow|^#nav/.test(h));
await page.click("#navWalk"); await sleep(800); await shot(P+"_12_night_fp_box"); 
await H.cast(P+"_13_sleep", 4000, 8, async()=>{ await sleep(100); await page.click("#navSleep"); });
await sleep(1500); log("MORNING", await st(), "|", await sub()); log((await hudLean()).filter(h=>/hudDay|objText|journey|NEXT|sleep|recap/i.test(h)));
await shot(P+"_14_morning_fp"); 
await H.look(120,40); await sleep(500); await shot(P+"_14_morning_bench_right");
await page.click("#navBench"); await sleep(1500); await shot(P+"_15_morning_workbench"); log("BENCH morning:", (await page.evaluate(()=>document.getElementById("partSpecCard").innerText+" // "+(document.getElementById("btnBenchNext")||document.getElementById("btnFitPart")||{}).textContent)).replace(/\n+/g," / ").slice(0,300));
await page.click("#navDyno"); await sleep(1500); await shot(P+"_15_morning_dyno"); log("DYNO morning:", (await page.evaluate(()=>document.getElementById("dynoPanel").innerText)).replace(/\n+/g," / ").slice(0,300));
await page.click("#navShip"); await sleep(1500); await shot(P+"_15_morning_ship"); log("SHIP morning:", (await page.evaluate(()=>document.getElementById("shipPanel").innerText)).replace(/\n+/g," / ").slice(-200));
await page.click("#navPhone"); await sleep(1200); await page.click("#btnAnswerPhone"); await sleep(1500); const lines=[]; lines.push(await page.evaluate(()=>document.getElementById("callTranscript").textContent));
for(let i=0;i<6;i++){ const nb=await page.$("#btnNextCallLine:not(.hidden)"); if(!nb||!(await nb.isVisible())) break; await nb.click(); await sleep(1200); lines.push(await page.evaluate(()=>document.getElementById("callTranscript").textContent)); }
log("CALL", lines); await shot(P+"_16_call_last");
await page.click("#btnAcceptPO"); await sleep(2500); await shot(P+"_17_ending_t2500"); log("AFTER PO", await st(), "|", await sub()); log("ENDING HUD", await hudLean());
await sleep(14000); await shot(P+"_17_ending_t16000"); log("ENDING HUD later", (await hudLean()).slice(0,30));
