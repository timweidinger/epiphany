// Re-test of K01 to K06 with real keys and mouse. Needs tools/proofs/act1_qa/fp_hook.js as an init script.
const P = process.env.PFX || "kc";
const BASE = process.env.BASE || "http://127.0.0.1:8817/";
const pose = () => page.evaluate(() => window.__qaFP ? window.__qaFP.getPose() : null);
const prompt = () => page.evaluate(() => { const p = document.getElementById("interactPrompt"); return p && !p.classList.contains("hidden") ? document.getElementById("interactText").textContent : ""; });
const locked = () => page.evaluate(() => !!document.pointerLockElement);
const hold = async (key, ms) => { await page.keyboard.down(key); await sleep(ms); await page.keyboard.up(key); await sleep(250); };
const turn = async (dx, dy = 0) => { const n = 10; for (let i = 0; i < n; i++) { await page.mouse.move(800 + dx * (i + 1) / n, 450 + dy * (i + 1) / n); await sleep(20); } };
await page.addInitScript({ path: "tools/proofs/act1_qa/fp_hook.js" });
await page.goto(BASE, { waitUntil: "load" }); await sleep(3000);
const fresh = await page.$("#btnStartFresh");
if (fresh && await fresh.isVisible()) { await fresh.click(); await sleep(400); if (await page.evaluate(() => window.__EPIPHANY__.getState().phase === "title")) await fresh.click(); } else await page.click("#btnStart");
await sleep(6000);
log("spawn pose", await pose(), "locked", await locked(), "hint", await page.evaluate(() => { const h = document.getElementById("fpLookHint"); return h && h.style.display; }));
await shot(P + "_00_spawn");
// K02: click to lock
await page.mouse.move(800, 450); await page.mouse.click(800, 450); await sleep(800);
log("K02 after click: locked", await locked(), "pose", await pose());
// mouse look: a real relative move
const before = await pose(); await turn(200); await sleep(400); const after = await pose();
log("K02 mouse move 200 px -> yaw", before && before.yaw, "->", after && after.yaw);
// K04: walk speed: hold W 1 s
let a = await pose(); await hold("KeyW", 1000); let b = await pose();
log("K04 W 1 s: moved", b && Math.hypot(b.x - a.x, b.z - a.z).toFixed(2), "m", a, b);
// K01: walk toward the car (left of spawn) for 5 s; record closest approach and screenshot
await page.mouse.move(800, 450); a = await pose();
await hold("KeyA", 5000); b = await pose(); log("K01 hold A 5 s:", a, "->", b); await shot(P + "_01_after_A5s");
await turn(-300, 120); await sleep(500); await shot(P + "_01_look_down_left"); log("prompt", await prompt());
// try to walk around the car: W for 6 s then S for 6 s
a = await pose(); await hold("KeyW", 6000); b = await pose(); log("K01 W 6 s:", a, "->", b); await shot(P + "_01_after_W6s");
await hold("KeyS", 8000); log("K01 S 8 s:", await pose()); await shot(P + "_01_after_S8s");
// look around to find the garage door and walk to it
for (let i = 0; i < 4; i++) { await turn(400); await sleep(400); await shot(P + "_02_spin_" + i); log("spin", i, await pose(), "prompt:", await prompt()); }
// K03: from spawn, can E reach anything across the room?
await page.evaluate(() => window.__qaFP && window.__qaFP.setPose && window.__qaFP.setPose({ x: 0.95, z: 0.35, yaw: 0.32, pitch: -0.1 }));
await sleep(600); log("K03 at spawn: prompt", await prompt(), await pose());
await shot(P + "_03_spawn_reach");
// K06: hold W, blur, release, focus
await page.keyboard.down("KeyW"); await sleep(300); await page.evaluate(() => window.dispatchEvent(new Event("blur"))); await page.keyboard.up("KeyW");
a = await pose(); await sleep(1500); b = await pose(); log("K06 after blur, still moving?", Math.hypot(b.x - a.x, b.z - a.z).toFixed(3), "m in 1.5 s");
log("controls hint:", await page.evaluate(() => document.getElementById("controlsHint") && document.getElementById("controlsHint").innerText));
