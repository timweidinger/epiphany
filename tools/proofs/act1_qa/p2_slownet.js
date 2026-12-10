// Slow connection: 10 Mbps down, cache off. Click Enter as soon as it is clickable, then watch what the player sees.
const cdp = await ctx.newCDPSession(page);
await cdp.send("Network.enable"); await cdp.send("Network.setCacheDisabled",{cacheDisabled:true});
await cdp.send("Network.emulateNetworkConditions",{offline:false,latency:40,downloadThroughput:10*1024*1024/8,uploadThroughput:2*1024*1024/8});
const t0=Date.now(); page.goto(process.env.QA_URL||"http://127.0.0.1:8817/",{waitUntil:"commit"}).catch(()=>{});
let clickedAt=null;
for(let i=0;i<400;i++){ await sleep(100); const ok=await page.evaluate(()=>{const b=document.getElementById("btnStartFresh")||document.getElementById("btnStart"); const v=[...document.querySelectorAll("#btnStart,#btnStartFresh")].find(x=>x.offsetParent); return !!v;}).catch(()=>false); if(ok){ clickedAt=Date.now()-t0; break; } }
log("button visible at ms", clickedAt); await shot("p2_09_slow_title_at_button");
await page.evaluate(()=>{const v=[...document.querySelectorAll("#btnStart,#btnStartFresh")].find(x=>x.offsetParent); v.click();});
for (const t of [500,2000,5000,9000,14000,20000]) { await sleep(Math.max(0,clickedAt+t-(Date.now()-t0))); await shot("p2_09_slow_enter_"+String(t).padStart(5,"0")); const g=await page.evaluate(()=>{const a=window.__EPIPHANY__; return {glb:a&&a.getGlbStatus&&a.getGlbStatus(), res:performance.getEntriesByType("resource").length, bytes:Math.round(performance.getEntriesByType("resource").reduce((x,r)=>x+r.encodedBodySize,0)/1e5)/10}}).catch(e=>String(e).slice(0,80)); log(t, JSON.stringify(g)); }
await cdp.send("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1}); await cdp.send("Network.setCacheDisabled",{cacheDisabled:false});
