const st=()=>page.evaluate(()=>{const s=window.__EPIPHANY__.getState(); return JSON.stringify({phase:s.phase,day:s.day,tod:s.timeOfDay,n:s.installedParts.length,dynoDone:s.dyno.completed,phoneStep:s.phoneStep,cash:s.cash})});
const sub=()=>page.evaluate(()=>{const b=document.getElementById("subtitleBar"); return !b.classList.contains("hidden") ? document.getElementById("subSpeaker").textContent+": "+document.getElementById("subText").textContent.slice(0,90) : ""});
const reloadResume = async (tag) => { const before = await st(); await page.reload({waitUntil:"load"}); await sleep(2500); await page.click("#btnContinue"); await sleep(3000); const after = await st(); log(tag, before===after ? "state identical" : "STATE DIFF\n  before "+before+"\n  after  "+after, "| sub:", await sub(), "| audio since load:", await page.evaluate(()=>window.__qa?JSON.stringify(__qa.audio):"no qa")); await shot("p2_05_reload_"+tag); };
await page.addInitScript({path:"tools/proofs/act1_qa/instr.js"});
await page.click("#navShip"); await sleep(1200); await page.click("#shipPanel .btnPrimary"); await sleep(1500); log("packed", await st());
await reloadResume("e_packed");
// sleep via the door with E (real path): door is to the right of spawn
await H.look(374,0); await sleep(300); await shot("p2_05_door_aim"); log("prompt", (await H.hud()).filter(h=>/interactText/.test(h)));
await page.keyboard.press("e"); await sleep(2500); log("slept via door", await st(), await sub());
// difficult: sleep again while ringing
await page.click("#navSleep"); await sleep(1500); log("sleep again while ringing:", await st(), await sub());
await reloadResume("f_morning_ringing");
log("ring sfx after reload (count of short bufs in 8s):"); await sleep(8000); log(await page.evaluate(()=>JSON.stringify(__qa.audio)));
await page.click("#navPhone"); await sleep(1000); await page.click("#btnAnswerPhone"); await sleep(1500); await page.click("#btnNextCallLine"); await sleep(1500); log("mid call", await st());
await reloadResume("g_mid_call");
log("phone panel after reload:", await page.evaluate(()=>document.getElementById("phonePanel").classList.contains("hidden")), (await H.hud()).filter(h=>/objText|interact/.test(h)));
