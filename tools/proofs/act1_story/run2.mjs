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
// Positions come from the runtime, which anchors them to the bench group and the car's nodes.
const P = await g.page.evaluate(() => window.EPIPHANY_ACT1.rt.debug.P);
const Q = await g.page.evaluate(() => window.EPIPHANY_ACT1.rt.debug.Q);
const at = (s, t) => g.fp(s[0], s[1], t[0], t[1], t[2]);
const B = (t) => [t[0], -1.55]; // in front of the bench, facing the item
const L = [P.valve[0] - 0.75, P.valve[2] + 0.15]; // the left aisle, beside the engine bay
const RES = [P.reservoir[0] + 0.75, P.reservoir[2] + 0.2]; // between the car's right side and the bench
// Beat 1
await use("stub"); await g.wait(900); 
await use("stub"); await g.wait(700);
// Beat 2
await at(L, P.cardboard); await g.wait(700); 
await use("cardboard"); await inStation(); 
await g.dbg("hold", true); await g.wait(900);  await done("cardboard_out"); await g.dbg("hold", false);

await done("drop_seen", 9000);  await g.wait(1200); 
await g.dbg("leave"); await noStation();
// Beat 3
await at(B(P.towelRoll), P.towelRoll); await g.wait(500); await use("towel"); await g.wait(350);  await g.wait(1100); 
await at(L, P.cardboard); await g.wait(400);
await use("cardboard"); await g.wait(1500);  await g.wait(1500);  await done("towel_dab", 9000); 
await g.wait(4500); await g.dbg("leave"); await noStation(); await g.idle();
// Beat 4
await at(B(P.dyeRest), P.dyeRest); await g.wait(500); await use("dye"); await g.wait(800); 
await at(RES, P.reservoir); await g.wait(500); 
await use("reservoir"); await g.wait(1700);  await g.wait(1500);  await g.wait(900);  await done("dye_in", 12000); await g.idle(); 
await use("jug"); await g.wait(800); await use("reservoir"); await g.wait(3000);  await g.wait(1500);  await done("coolant_in", 15000); await g.idle(); 
// Beat 5
await g.fp(0.5, 1.2, 0.5, 0.6, 3.08); await g.wait(600); 
await use("fob"); await g.wait(700); await g.fp(0.1, 0.4, -1.65, 0.8, 0.3); await g.wait(400); await use("car_fob"); await g.wait(1500); 
await g.fp(0.5, 1.2, 0.5, 0.6, 3.08); await g.wait(300);
await use("door"); await inStation(); await g.dbg("hold", true); await g.wait(1100);  await flag("doorOpen", true); await g.wait(600); await g.dbg("hold", false); await noStation(); 
await g.idle(); await g.fp(0.2, 0.9, -1.6, 0.7, 1.2); await g.wait(500);
await use("car_fob"); await done("engine_on", 20000); await g.wait(2500); 
await at(B(P.thermoRest), P.thermoRest); await g.wait(300); await use("thermo"); await g.wait(900); 
await at(L, P.hoseClip); await g.wait(400); await use("hose"); await g.wait(1500);  await g.wait(6000);  await done("idle_done", 90000); await g.wait(600); 
console.log("thermo", await g.dbg("thermo"), "clock", await g.dbg("clock"));
await g.dbg("leave"); await g.wait(800);
// Beat 6
await use("fob"); await g.wait(700); await g.fp(0.1, 0.4, -1.65, 0.8, 0.3); await use("car_fob"); await done("engine_off", 20000);
await g.fp(0.5, 1.2, 0.5, 0.6, 3.08); await g.wait(300); await use("door"); await inStation(); await g.dbg("hold", true); await flag("doorOpen", false); await noStation(); await g.dbg("hold", false); await g.idle();
await g.fp(2.2, -0.1, 3.39, 1.3, -0.38); await g.wait(500);  await use("switch"); await g.wait(900); 
await done("dark", 8000);
await at(B(P.flashRest), P.flashRest); await use("flash"); await g.wait(1200);
await at(L, [P.drip[0], 0.02, P.drip[2]]); await g.wait(900);  await done("uv_trail", 8000);
await at(L, [(P.valve[0] + P.drip[0]) / 2, 0.45, (P.valve[2] + P.drip[2]) / 2]); await g.wait(1200); 
await at(L, P.valve); await g.wait(2600);  await done("uv_crack", 20000); await g.wait(600); 
console.log("stage 1 done", (await g.dbg("state")).order.length, "clock", await g.dbg("clock"));
const hold = async (id, max = 30000) => { await g.dbg("hold", true); await done(id, max); await g.dbg("hold", false); };
// Beat 7: light on, the manual
await g.fp(2.2, -0.1, 3.39, 1.3, -0.38); await g.wait(400); await use("switch"); await g.wait(1200); await flag("lightOn", true);
await at([Q.manualShelf[0] - 0.35, -1.5], Q.manualShelf); await g.wait(800); await shot("b7_shelf");
await use("manual"); await done("manual_open", 15000); await g.wait(900); await shot("b7_open"); await g.wait(2600);
await use("manual"); await g.wait(450); await shot("b7_turning"); await done("manual_page", 10000); await g.wait(600); await shot("b7_spec");
await use("manual"); await g.idle(); await at(B(Q.manualBench), Q.manualBench); await g.wait(800); await shot("b7_on_bench");
// Beat 8: too hot, the pan, the stool, the drain
await at(L, Q.manifold); await g.wait(1500); await shot("b8_shimmer");
await use("valve_reach"); await g.wait(400); await shot("b8_reach"); await g.wait(1600); await noStation();
await use("pan"); await inStation(); await shot("b8_pan_start"); await hold("pan_under", 20000); await g.wait(500); await shot("b8_pan_under"); await g.dbg("leave"); await noStation();
await use("stool"); await inStation(); await g.wait(4000); await shot("b8_lapse"); await done("cooled", 90000); await noStation();
await use("cock_free"); await inStation(); await use("cock"); await g.dbg("hold", true); await g.wait(3200); await g.dbg("hold", false); await shot("b8_drain"); await done("drained", 30000); await noStation(); await shot("b8_drained_stand");
// Beat 9: removal
await at(L, Q.driver); await g.wait(800); await shot("b9_tools_fender");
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
await at(B(Q.vise), Q.vise); await g.wait(500);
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
