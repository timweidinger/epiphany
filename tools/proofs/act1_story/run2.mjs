import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open();
let n = 0;
const shot = async (name) => { n++; await g.shot(`${out}/${String(n).padStart(2, "0")}_${name}.png`); };
const done = async (id, max = 20000) => { const t0 = Date.now(); while (Date.now() - t0 < max * 4) { if ((await g.dbg("state")).done[id]) return true; await g.wait(100); } console.log("TIMEOUT waiting for", id, JSON.stringify(await g.dbg("state")).slice(0,300), "held", await g.dbg("held"), "station", JSON.stringify(await g.dbg("station")), "busy", await g.dbg("busy")); await g.shot(out + "/zz_fail.png"); await g.browser.close(); process.exit(1); };
const inStation = async () => { for (let i = 0; i < 100; i++) { const st = await g.dbg("station"); if (st && st.k >= 1) return; await g.wait(100); } console.log("station never ready"); };
const flag = async (name, val) => { for (let i = 0; i < 200; i++) { if ((await g.dbg("state")).flags[name] === val) return; await g.wait(100); } console.log("flag timeout", name); };
const noStation = async () => { for (let i = 0; i < 100; i++) { if (!(await g.dbg("station"))) return; await g.wait(100); } };
const use = async (id) => { const r = await g.dbg("use", id); if (r !== "ok") console.log("use", id, r); return r; };
// Beat 1
await use("stub"); await g.wait(900); 
await use("stub"); await g.wait(700);
// Beat 2
await g.fp(-0.55, -1.28, -1.0, 0.0, -2.05); await g.wait(700); 
await use("cardboard"); await inStation(); 
await g.dbg("hold", true); await g.wait(900);  await done("cardboard_out"); await g.dbg("hold", false);

await done("drop_seen", 9000);  await g.wait(1200); 
await g.dbg("leave"); await noStation();
// Beat 3
await g.fp(-0.3, -1.4, -0.56, 1.0, -2.21); await g.wait(500); await use("towel"); await g.wait(350);  await g.wait(1100); 
await g.fp(-0.55, -1.28, -1.0, 0.0, -2.05); await g.wait(400);
await use("cardboard"); await g.wait(1500);  await g.wait(1500);  await done("towel_dab", 9000); 
await g.wait(4500); await g.dbg("leave"); await noStation(); await g.idle();
// Beat 4
await g.fp(-0.3, -1.4, -0.38, 0.95, -2.2); await g.wait(500); await use("dye"); await g.wait(800); 
await g.fp(-0.55, -1.2, -0.89, 0.75, -1.125); await g.wait(500); 
await use("reservoir"); await g.wait(1700);  await g.wait(1500);  await g.wait(900);  await done("dye_in", 12000); await g.idle(); 
await use("jug"); await g.wait(800); await use("reservoir"); await g.wait(3000);  await g.wait(1500);  await done("coolant_in", 15000); await g.idle(); 
// Beat 5
await g.fp(0.5, 1.2, 0.5, 0.6, 3.08); await g.wait(600); 
await use("fob"); await g.wait(700); await g.fp(0.2, 0.6, -1.7, 0.8, 0.3); await g.wait(400); await use("car_fob"); await g.wait(1500); 
await g.fp(0.5, 1.2, 0.5, 0.6, 3.08); await g.wait(300);
await use("door"); await inStation(); await g.dbg("hold", true); await g.wait(1100);  await flag("doorOpen", true); await g.wait(600); await g.dbg("hold", false); await noStation(); 
await g.idle(); await g.fp(0.6, 0.9, -1.6, 0.7, 1.2); await g.wait(500);
await use("car_fob"); await done("engine_on", 20000); await g.wait(2500); 
await g.fp(-0.3, -1.4, -0.1, 0.92, -2.2); await g.wait(300); await use("thermo"); await g.wait(900); 
await g.fp(-0.55, -1.28, -1.575, 0.82, -1.4); await g.wait(400); await use("hose"); await g.wait(1500);  await g.wait(6000);  await done("idle_done", 90000); await g.wait(600); 
console.log("thermo", await g.dbg("thermo"), "clock", await g.dbg("clock"));
await g.dbg("leave"); await g.wait(800);
// Beat 6
await use("fob"); await g.wait(700); await g.fp(0.2, 0.6, -1.7, 0.8, 0.3); await use("car_fob"); await done("engine_off", 20000);
await g.fp(0.5, 1.2, 0.5, 0.6, 3.08); await g.wait(300); await use("door"); await inStation(); await g.dbg("hold", true); await flag("doorOpen", false); await noStation(); await g.dbg("hold", false); await g.idle();
await g.fp(2.2, -0.1, 3.39, 1.3, -0.38); await g.wait(500);  await use("switch"); await g.wait(900); 
await done("dark", 8000);
await g.fp(-0.3, -1.4, -0.25, 0.92, -2.19); await use("flash"); await g.wait(1200);
await g.fp(-0.55, -1.28, -1.3, 0.0, -2.2); await g.wait(900);  await done("uv_trail", 8000);
await g.fp(-0.55, -1.28, -1.5, 0.6, -1.55); await g.wait(1200); 
await g.fp(-0.55, -1.28, -1.645, 0.822, -1.24); await g.wait(2600);  await done("uv_crack", 20000); await g.wait(600); 
console.log("stage 1 done", (await g.dbg("state")).order.length, "clock", await g.dbg("clock"));
const hold = async (id, max = 30000) => { await g.dbg("hold", true); await done(id, max); await g.dbg("hold", false); };
// Beat 7: light on, the manual
await g.fp(2.2, -0.1, 3.39, 1.3, -0.38); await g.wait(400); await use("switch"); await g.wait(1200); await flag("lightOn", true);
await g.fp(2.2, -1.28, 2.25, 1.5, -2.62); await g.wait(800); await shot("b7_shelf");
await use("manual"); await done("manual_open", 15000); await g.wait(900); await shot("b7_open"); await g.wait(2600);
await use("manual"); await g.wait(450); await shot("b7_turning"); await done("manual_page", 10000); await g.wait(600); await shot("b7_spec");
await use("manual"); await g.idle(); await g.fp(0.9, -1.4, 1.06, 0.9, -2.27); await g.wait(800); await shot("b7_on_bench");
// Beat 8: too hot, the pan, the stool, the drain
await g.fp(-0.55, -0.9, -1.5, 0.95, -1.05); await g.wait(1500); await shot("b8_shimmer");
await use("valve_reach"); await g.wait(400); await shot("b8_reach"); await g.wait(1600); await noStation();
await use("pan"); await inStation(); await shot("b8_pan_start"); await hold("pan_under", 20000); await g.wait(500); await shot("b8_pan_under"); await g.dbg("leave"); await noStation();
await use("stool"); await inStation(); await g.wait(4000); await shot("b8_lapse"); await done("cooled", 90000); await noStation();
await use("cock_free"); await inStation(); await use("cock"); await g.dbg("hold", true); await g.wait(3200); await g.dbg("hold", false); await shot("b8_drain"); await done("drained", 30000); await noStation(); await shot("b8_drained_stand");
// Beat 9: removal
await g.fp(-0.55, -0.6, -0.77, 0.84, -0.55); await g.wait(800); await shot("b9_tools_fender");
await use("driver"); await g.wait(700);
await use("valve_bay"); await inStation(); await shot("b9_bay");
for (const c of ["a", "b", "c"]) { await use("clamp_" + c); await g.wait(300); if (c === "a") { await g.dbg("hold", true); await g.wait(1000); await shot("b9_clamp_turning"); await done("clamp_a"); await g.dbg("hold", false); } else await hold("clamp_" + c); await g.idle(); }
await shot("b9_clamps_loose");
await use("hose_a"); await hold("hose_a"); await g.idle();
await use("hose_b"); await g.dbg("hold", true); await g.wait(2500); await g.dbg("hold", false); await g.wait(800); await shot("b9_hose_stuck");
await use("hose_b"); await hold("hose_b"); await g.idle();
await use("hose_c"); await hold("hose_c"); await g.idle(); await shot("b9_hoses_off");
await use("ratchet"); await g.wait(700);
await use("bolt_a"); await g.dbg("hold", true); await g.wait(1200); await shot("b9_ratchet"); await done("bolt_a"); await g.dbg("hold", false); await g.idle();
await use("bolt_b"); await hold("bolt_b"); await g.idle();
await use("valve_lift"); await done("valve_out"); await g.wait(700); await shot("b9_valve_out"); await noStation();
// Beat 10: vise, saw, halves, parts
await g.fp(-0.55, -1.28, -1.0, 1.0, -2.2); await g.wait(500);
await use("vise_place"); await inStation(); await g.idle(); await shot("b10_in_jaws_open"); await hold("valve_in_vise"); await g.wait(400); await shot("b10_vise_shut");
await use("saw"); await g.wait(800); await use("valve_saw"); await g.dbg("hold", true);
for (let i = 0; i < 90 && !(await g.dbg("state")).done.sawn; i++) { await g.dbg("nudge", i % 2 ? -120 : 120, 0); await g.page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))); if (i === 14) await shot("b10_sawing"); }
await g.dbg("hold", false); await done("sawn", 10000); await g.idle(); await shot("b10_sawn");
await use("valve_open"); await hold("halves_apart"); await g.idle(); await g.wait(400); await shot("b10_apart");
await use("spring"); await g.wait(1400); await shot("b10_spring");
await use("top_half"); await g.wait(1400); await shot("b10_bore");
await use("core"); await done("core_seen", 8000); await g.wait(800); await shot("b10_core");
const st = await g.dbg("state");
console.log("done:", st.order.join(","));
console.log("voice:", (await g.dbg("voiceLog")).join(","));
console.log("clock", await g.dbg("clock"), "stage2", JSON.stringify(await g.dbg("stage2")));
console.log("fps", await g.page.evaluate(() => window.__EPIPHANY__.getFps())); console.log("errs:", JSON.stringify(g.errs.slice(0, 8)));
await g.browser.close();
