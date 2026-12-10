// Audio pass: new game, build fast, run the dyno, log output level (dBFS RMS per AudioContext) and every buffer start.
// Builds through the debug API: the hands-on bench has no Fit button. installNextPart arms the torque step for a bolt, commitTorque(12.0) seats it.
const fit = () => page.evaluate(() => { const E = window.__EPIPHANY__; if (E.getState().installedParts.length < 20) { E.installNextPart(); E.commitTorque(12.0); } });
const mark=(m)=>page.evaluate((m)=>{ __qa.audio.push([Math.round(performance.now()-__qa.t0),"MARK",m]); },m);
const series=(from,to)=>page.evaluate(({from,to})=>{ const by={}; for(const r of __qa.rms){ if(r[0]<from||r[0]>to) continue; (by[r[3]]=by[r[3]]||[]).push(r[1]); } return by; },{from,to});
const now=()=>page.evaluate(()=>Math.round(performance.now()-__qa.t0));
await page.addInitScript({path:"tools/proofs/act1_qa/instr.js"});
await page.goto((process.env.QA_URL || "http://127.0.0.1:8817/"),{waitUntil:"load"}); await sleep(2500);
await page.click("#btnStartFresh"); await sleep(30000); // let both intro lines finish
let t=await now(); log("intro window levels (per context, 250 ms steps, dBFS):", JSON.stringify(await series(t-29000,t)));
await mark("quiet garage 6s"); await sleep(6000); t=await now(); log("ambient only:", JSON.stringify(await series(t-6000,t)));
await page.click("#navBench"); await sleep(1000);
await mark("install x16"); for(let i=0;i<16;i++){ await fit(); await sleep(900); }
t=await now(); log("during installs:", JSON.stringify(await series(t-14400,t)));
for (let b=0;b<3;b++){ await fit(); await sleep(200); await sleep(900); }
await fit(); await sleep(8000);
await page.click("#navDyno"); await sleep(1500); await mark("dyno run start"); const t1=await now(); await page.click("#btnRunDyno");
let done=null; for(let i=0;i<80;i++){ await sleep(500); const ph=await page.evaluate(()=>window.__EPIPHANY__.getState().phase); if(ph==="eureka"){ done=await now(); break; } }
log("dyno run length ms:", done-t1); await mark("eureka"); await sleep(13000); t=await now();
log("dyno run levels:", JSON.stringify(await series(t1,done))); log("after eureka levels:", JSON.stringify(await series(done,t)));
log("audio events:", JSON.stringify(await page.evaluate(()=>__qa.audio)));
log("subs:", JSON.stringify(await page.evaluate(()=>__qa.subs)));
log("osc count", await page.evaluate(()=>__qa.oscCount), "errs", await page.evaluate(()=>__qa.errs), "frame gaps >120ms:", await page.evaluate(()=>__qa.gaps.length));
