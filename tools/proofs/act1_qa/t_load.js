// Startup timing: navigation timing, long tasks, time until the title button is clickable and the garage is ready.
const url = process.env.QA_URL || "http://127.0.0.1:8817/";
await page.addInitScript(() => { window.__lt=[]; try{ new PerformanceObserver(l=>{for(const e of l.getEntries()) window.__lt.push([Math.round(e.startTime),Math.round(e.duration)]);}).observe({entryTypes:["longtask"]}); }catch(e){} });
const t0=Date.now();
await page.goto(url,{waitUntil:"commit"});
let titleAt=null, ldAt=null;
for (let i=0;i<400;i++){ await sleep(100);
  const r = await Promise.race([page.evaluate(()=>({btn:!!document.querySelector("#titleScreen button, button"), rs:document.readyState, ld: !!(window.__epiphanyLookdev&&window.__epiphanyLookdev.photoIblLoaded)})), sleep(90).then(()=>null)]);
  if(r){ if(!titleAt&&r.btn) titleAt=Date.now()-t0; if(r.ld){ldAt=Date.now()-t0;break;} } }
await sleep(1500);
const nav=await page.evaluate(()=>{const n=performance.getEntriesByType("navigation")[0]; return {domInteractive:Math.round(n.domInteractive),load:Math.round(n.loadEventEnd),fcp:Math.round((performance.getEntriesByName("first-contentful-paint")[0]||{}).startTime||0), longtasks:window.__lt, bytes: performance.getEntriesByType("resource").reduce((a,r)=>a+r.encodedBodySize,0), n:performance.getEntriesByType("resource").length, heap: performance.memory&&Math.round(performance.memory.usedJSHeapSize/1048576)}});
log({titleAt,ldAt,nav});
