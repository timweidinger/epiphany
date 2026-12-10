// Regression part 2: assembly, dyno, ship, sleep, call, ending. Continues from a fresh game already in the garage.
const P = process.env.PFX || "r";
const st=()=>page.evaluate(()=>{const s=window.__EPIPHANY__.getState(); return JSON.stringify({phase:s.phase,day:s.day,tod:s.timeOfDay,n:s.installedParts.length,dyno:s.dyno&&s.dyno.completed,cash:s.cash})});
const sub=()=>page.evaluate(()=>{const b=document.getElementById("subtitleBar"); return b&&!b.classList.contains("hidden") ? document.getElementById("subSpeaker").textContent+": "+document.getElementById("subText").textContent.slice(0,140) : ""});
const tv=()=>page.evaluate(()=>parseFloat(document.getElementById("torqueVal").textContent));
const hudLean=async()=>(await H.hud()).filter(h=>!/span\.lbl|journeyArrow|^#nav/.test(h));
const T=()=>Date.now();
await page.click("#navBench"); await sleep(1500); await shot(P+"_02_bench"); log("BENCH HUD", await hudLean());
await page.click("#btnFitPart"); await sleep(1500); await page.click("#btnFitPart"); await sleep(1500);
await H.cast(P+"_03_part3_thread", 2600, 8, async()=>{ await sleep(100); await page.click("#btnFitPart"); });
let t0=T(); for(let i=0;i<13;i++){ await page.click("#btnFitPart"); await sleep(250); } log("13 rapid clicks ->", await st(), "in ms", T()-t0);
for(let w=0;w<40;w++){ if(JSON.parse(await st()).n>=16) break; await page.click("#btnFitPart").catch(()=>{}); await sleep(700); }
log("at 16?", await st()); await shot(P+"_04_at16");
await H.cast(P+"_05_bolt1", 5000, 8, async()=>{ await page.click("#btnFitPart"); await sleep(300); for(let i=0;i<600;i++){ const v=await tv(); if(v>=11.4&&v<=12.6){ await page.keyboard.press("Space"); break;} await sleep(10);} });
for (let b=0;b<2;b++){ await page.click("#btnFitPart"); await sleep(300); for(let i=0;i<600;i++){ const v=await tv(); if(v>=11.4&&v<=12.6){ await page.keyboard.press("Space"); break;} await sleep(10);} await sleep(1500); }
for(let w=0;w<10;w++){ if(JSON.parse(await st()).n>=20) break; await page.click("#btnFitPart").catch(()=>{}); await sleep(1200); }
log("built", await st()); await shot(P+"_06_built");
await page.click("#navDyno"); await sleep(1500); await shot(P+"_07_dyno"); t0=T(); await page.click("#btnRunDyno");
for(let i=0;i<400;i++){ await sleep(250); if(JSON.parse(await st()).phase!=="dyno_running" && i>2) break; } log("DYNO run ms", T()-t0, await st(), "|", await sub()); await shot(P+"_08_eureka"); log("EUREKA HUD", await hudLean());
await page.click("#navShip"); await sleep(1500); await shot(P+"_09_ship_before"); log("SHIP panel", (await page.evaluate(()=>document.getElementById("shipPanel").innerText)).replace(/\n+/g," / ").slice(0,500));
await H.cast(P+"_10_pack", 5000, 8, async()=>{ await sleep(100); await page.click("#shipPanel .btnPrimary"); });
await sleep(1500); await shot(P+"_11_packed"); log("PACKED", await st(), "|", await sub(), "|", (await page.evaluate(()=>document.getElementById("shipPanel").innerText)).replace(/\n+/g," / ").slice(-260));
log("PACKED HUD", (await hudLean()).filter(h=>/objText|journey|NEXT|hudDay/.test(h)));
