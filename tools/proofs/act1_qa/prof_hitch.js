// CPU-profile a sequence of view switches and print the JS stacks that were on the main thread during any frame gap > 1 s.
await page.addInitScript(()=>{});
await page.evaluate(()=>{ window.__gaps=[]; let last=performance.now(); const f=t=>{ if(t-last>1000) window.__gaps.push([Math.round(last),Math.round(t-last)]); last=t; requestAnimationFrame(f)}; requestAnimationFrame(f); });
const cdp = await ctx.newCDPSession(page);
await cdp.send("Profiler.enable"); await cdp.send("Profiler.setSamplingInterval",{interval:2000}); await cdp.send("Profiler.start");
const seq = (process.env.SEQ||"#navDyno,#navWalk,#navDyno,#navShip,#navBench,#navWalk").split(",");
for (const b of seq) { await page.click(b); await sleep(3500); }
const {profile} = await cdp.send("Profiler.stop");
const gaps = await page.evaluate(()=>window.__gaps); log("gaps [startMs,lenMs]", gaps);
const byId=new Map(profile.nodes.map(n=>[n.id,n])); const parent=new Map(); profile.nodes.forEach(n=>(n.children||[]).forEach(c=>parent.set(c,n.id)));
const key=n=>n.callFrame.functionName+"@"+n.callFrame.url.split("/").pop()+":"+n.callFrame.lineNumber;
// longest contiguous runs of non-idle samples
let runs=[], cur=null, t=profile.startTime;
profile.samples.forEach((id,i)=>{ t+=profile.timeDeltas[i]; const n=byId.get(id); const idle=/^\(idle\)/.test(n.callFrame.functionName); if(!idle){ if(!cur) cur={start:t,dur:0,self:new Map(),stacks:new Map()}; cur.dur+=profile.timeDeltas[i]; const k=key(n); cur.self.set(k,(cur.self.get(k)||0)+profile.timeDeltas[i]); let st=[],c=id; while(c&&st.length<14){ st.push(key(byId.get(c))); c=parent.get(c);} const sk=st.join(" < "); cur.stacks.set(sk,(cur.stacks.get(sk)||0)+profile.timeDeltas[i]); } else if(cur){ runs.push(cur); cur=null; } });
if(cur) runs.push(cur);
runs.sort((a,b)=>b.dur-a.dur);
for(const r of runs.slice(0,3)){ log("RUN ms", Math.round(r.dur/1000)); log([...r.self.entries()].sort((a,b)=>b[1]-a[1]).slice(0,10).map(e=>Math.round(e[1]/1000)+"ms "+e[0])); log("TOP STACK", [...r.stacks.entries()].sort((a,b)=>b[1]-a[1])[0]); }
