// End-to-end proof of the prologue against the state model (epi-logic). Four parts:
//   1. Play it through, driving it the way epi-story's tools/proofs/act1_story/prologue_run.mjs does, and in every
//      scene check that the runtime's space and the HUD task word match SIM.PROLOGUE_PHASES, with no invariant findings.
//   2. The Saturday cut: discovery day 1 at 8:10 AM, the garage map under first person, no plant space or prologue
//      prop left in the scene, the test hooks gone, n_open_pro playing.
//   3. Resume a save in each of the ten scenes: it starts in that scene's space, seated where the table says so,
//      waiting on its gate.
//   4. Switch off: a new game starts the discovery, and a prologue save loads as the discovery start.
// Console errors fail every part.
// Usage: PLAYWRIGHT_PATH=<playwright module dir> node tools/proofs/prologue_e2e.mjs <baseUrl of dist/index.html> <outDir>
//   Serve a fresh dist/ (bash build.sh) on a port you have checked is yours.
import { createRequire } from "node:module";
import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH);
const BASE = process.argv[2], OUT = process.argv[3];
const SAVE_KEY = "epiphany_save_v1";
const failures = [];
const fail = (where, what) => { failures.push(where + ": " + what); console.log("FAIL", where + ":", what); };
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"] });

async function openGame(where, { prologue = true } = {}) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 720 } });
  await context.addInitScript((pro) => {
    localStorage.setItem("epiphany_dev_discovery", "1");
    if (pro) localStorage.setItem("epiphany_dev_prologue", "1"); else localStorage.removeItem("epiphany_dev_prologue");
  }, prologue);
  const page = await context.newPage();
  const errs = [];
  page.on("pageerror", (e) => errs.push(String(e).slice(0, 240)));
  page.on("console", (m) => { if (m.type() === "error") errs.push(m.text().slice(0, 240)); });
  await page.goto(BASE, { waitUntil: "domcontentloaded", timeout: 240000 });
  await page.waitForFunction(() => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_SIM, null, { timeout: 240000 });
  const g = {
    page, errs, context,
    wait: (ms) => page.waitForTimeout(ms),
    shot: (name) => page.screenshot({ path: path.join(OUT, name + ".png"), timeout: 180000 }),
    H: (fn, ...a) => page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue ? window.__EPIPHANY__.prologue[fn](...a) : (fn === "view" ? null : "gone"), [fn, a]),
    // What the state says about the current scene, and what the player sees of it.
    sample: () => page.evaluate(() => {
      const S = window.__EPIPHANY__.getState(), W = window.EPIPHANY_WORLD, P = window.__EPIPHANY__.prologue;
      const pv = W.getPrologueView(S), tw = document.getElementById("taskWord");
      return { phase: S.phase, day: S.day, clockMin: S.clockMin, pro: pv, word: W.getObjective(S).word, hudWord: tw ? tw.dataset.word || "" : null,
        bad: W.checkInvariants(S), rt: P ? P.view() : null };
    }),
    // Waits for the loading screen to lift; false if it is still up after max ms.
    clear: async (max = 180000) => {
      const t0 = Date.now();
      while (Date.now() - t0 < max) {
        if (await page.evaluate(() => { const el = document.getElementById("epiLoadScreen"); return !el || el.classList.contains("hidden") || el.classList.contains("lifting"); })) return true;
        await page.waitForTimeout(300);
      }
      return false;
    },
    done: async () => { if (errs.length) fail(where, "console errors: " + JSON.stringify(errs.slice(0, 5))); await context.close(); }
  };
  return g;
}
const phases = await (async () => { const g = await openGame("table"); const t = await g.page.evaluate(() => window.EPIPHANY_SIM.PROLOGUE_PHASES.map((p) => ({ id: p.id, space: p.space, word: p.word, seated: !!p.seated, startAt: p.startAt }))); await g.context.close(); return t; })();
const byId = Object.fromEntries(phases.map((p) => [p.id, p]));

// ---------- 1 and 2: the whole prologue ----------
{
  const g = await openGame("play");
  await g.page.evaluate(() => window.__EPIPHANY__.startNew());
  const seen = {}; // phase -> { spaces, words, hudWords, bad }
  let voice = [];
  const note = async () => {
    const s = await g.sample();
    if (s.rt && s.rt.voiceLog) voice = Array.from(new Set(voice.concat(s.rt.voiceLog)));
    const id = s.pro.active ? s.pro.phase : null;
    if (!id || !s.rt || s.rt.phase !== id) return s;
    const e = seen[id] || (seen[id] = { spaces: [], words: new Set(), hudWords: new Set(), bad: new Set() });
    if (s.rt.space && !e.spaces.includes(s.rt.space)) e.spaces.push(s.rt.space);
    e.words.add(s.word); e.hudWords.add(s.hudWord); s.bad.forEach((b) => e.bad.add(b));
    return s;
  };
  const until = async (what, test, max = 60000) => {
    const t0 = Date.now();
    while (Date.now() - t0 < max) { const s = await note(); if (s.rt && test(s.rt)) return s.rt; if (!s.rt && test({ phase: null })) return null; await g.wait(150); }
    fail("play", "timed out at " + what + ", waiting for " + JSON.stringify(((await g.sample()).rt || {}).waitingFor));
  };
  const loaded = async () => { for (let i = 0; i < 400; i++) { const l = await g.page.evaluate(() => window.__EPIPHANY__.getPrologueLoading && window.__EPIPHANY__.getPrologueLoading()); if (!l || !l.active) return; await g.wait(300); } };
  const heard = async (id, max = 40000) => { const t = Date.now(); while (Date.now() - t < max) {
    const l = await g.page.evaluate(() => { const P = window.__EPIPHANY__.prologue, R = window.EPIPHANY_ACT1 && window.EPIPHANY_ACT1.rt; return (P ? P.view().voiceLog : []).concat(R ? R.debug.voiceLog() : []); });
    voice = Array.from(new Set(voice.concat(l))); if (voice.includes(id)) return true; await note(); await g.wait(200); } fail("play", "never heard " + id); return false; };
  const act = async (a) => { const r = await g.H("interact", a); if (r !== "ok") fail("play", "interact " + a + " returned " + r); };
  // A zone gate can already have fired on the way (the scene then moved to another space): only a node missing
  // from the space the player is still in is a failure.
  const zone = async (n) => {
    const r = await g.H("approach", n);
    if (r !== "ok") { const v = (await g.sample()).rt; if (!v || n.indexOf(v.space + "_") === 0) fail("play", "approach " + n + " returned " + r + " in " + (v && v.space)); else console.log("note: " + n + " skipped, the scene already moved on to " + v.space); }
    await g.wait(300);
  };
  const look = async (n) => { await g.H("lookAt", n); await g.wait(400); };

  await until("lot seated", (v) => v.phase === "lot" && v.seated); await loaded(); await g.clear(); await g.wait(1000); await g.shot("e2e_01_lot");
  await heard("p_pro_early"); await g.H("standUp"); await g.wait(1000);
  await zone("plant_lot_entrance_door"); await look("plant_lot_entrance_door"); await act("plant_lot_entrance_door");
  await until("clock_in", (v) => v.phase === "clock_in" && v.space === "plant_entrance"); await loaded(); await g.wait(2000); await g.shot("e2e_02_clock_in");
  await zone("plant_entrance_flyer"); await look("plant_entrance_flyer"); await heard("p_pro_flyer"); await heard("p_pro_nothing");
  await zone("plant_entrance_locker"); await look("plant_entrance_locker"); await act("plant_entrance_locker"); await g.wait(1200);
  await zone("plant_entrance_time_clock"); await look("plant_entrance_time_clock"); await act("plant_entrance_time_clock");
  await until("press", (v) => v.phase === "press" && v.space === "plant_floor"); await g.wait(1500); await g.shot("e2e_03_press");
  for (let i = 0; i < 6; i++) { await until("bracket " + i, (v) => !v.carrying && v.moved === i, 20000); await act("plant_floor_out_conveyor"); await g.wait(400); }
  await until("follow", (v) => v.phase === "follow"); await g.wait(1500); await g.shot("e2e_04_follow");
  await until("dale lines", (v) => v.ready.follow, 60000); await zone("plant_floor_office_door");
  await until("take_envelope", (v) => v.phase === "take_envelope"); await g.wait(1500); await g.shot("e2e_05_take_envelope");
  await until("envelope ready", (v) => v.ready.envelope, 90000); await act("plant_floor_envelope");
  await until("return_badge", (v) => v.phase === "return_badge"); await until("badge ready", (v) => v.ready.badge, 30000); await g.shot("e2e_06_return_badge");
  await act("plant_floor_badge_drop");
  await until("walk_out", (v) => v.phase === "walk_out" && !v.seated, 30000); await g.wait(800); await g.shot("e2e_07_walk_out");
  await zone("plant_floor_office_door"); await heard("p_pro_dont_look"); await zone("plant_floor_door_entrance");
  await until("clear_locker", (v) => v.phase === "clear_locker" && v.space === "plant_entrance"); await loaded(); await g.wait(1500); await g.shot("e2e_08_clear_locker");
  await zone("plant_entrance_locker"); await look("plant_entrance_locker"); await act("plant_entrance_locker");
  await until("bagged", (v) => v.ready.bagged); await heard("p_pro_money");
  await zone("plant_entrance_time_clock"); await heard("p_pro_badge"); await zone("plant_entrance_door_lot");
  await until("to_car", (v) => v.phase === "to_car" && v.space === "plant_lot"); await loaded(); await heard("p_pro_okay"); await g.clear(); await g.shot("e2e_09_to_car");
  await zone("plant_lot_car_door"); await look("plant_lot_car_door"); await act("plant_lot_car_door");
  await until("drive", (v) => v.phase === "drive" && v.drive >= 6, 60000); await g.shot("e2e_10_drive");
  await until("garage", (v) => v.phase === null, 90000);

  for (const p of phases) {
    const e = seen[p.id];
    if (!e) { fail("play " + p.id, "the scene was never seen"); continue; }
    // The scene opens on a fade from the previous scene's space; it must settle in its own.
    const prev = phases[phases.indexOf(p) - 1];
    const spaces = e.spaces.filter((x, i) => !(i === 0 && e.spaces.length > 1 && prev && x === prev.space)), words = [...e.words], hud = [...e.hudWords].filter((w) => w !== "");
    if (spaces.length !== 1 || spaces[0] !== p.space) fail("play " + p.id, "runtime spaces " + JSON.stringify(spaces) + ", table says " + p.space);
    if (words.length !== 1 || words[0] !== p.word) fail("play " + p.id, "task words " + JSON.stringify(words) + ", table says " + p.word);
    if (hud.some((w) => w !== p.word)) fail("play " + p.id, "the HUD showed " + JSON.stringify(hud) + ", table says " + p.word);
    if (e.bad.size) fail("play " + p.id, "invariants: " + JSON.stringify([...e.bad]));
  }
  console.log("scenes", JSON.stringify(Object.fromEntries(Object.entries(seen).map(([k, e]) => [k, { spaces: e.spaces, words: [...e.words], hud: [...e.hudWords] }]))));

  // The Saturday cut.
  await heard("n_open_pro", 180000); await g.wait(1500); await g.shot("e2e_11_saturday");
  const cut = await g.page.evaluate(() => {
    const E = window.__EPIPHANY__, S = E.getState(), sc = E.getScene().scene, fp = E.fp, pose = fp.getPose();
    const leftovers = []; sc.traverse((o) => { if (o.visible && /^(plant_|prologue_)/.test(o.name) && o.parent === sc) leftovers.push(o.name); });
    return { phase: S.phase, day: S.day, clockMin: S.clockMin, prologue: S.prologue, hooks: !!E.prologue, garage: E.getWorldProbe().scene.glbGarageLoaded,
      pose: { x: pose.x, z: pose.z }, leftovers, bad: window.EPIPHANY_WORLD.checkInvariants(S) };
  });
  console.log("cut", JSON.stringify(cut));
  if (cut.day !== 1 || cut.clockMin !== 490) fail("cut", "the discovery must start Saturday 8:10 AM, got day " + cut.day + " minute " + cut.clockMin);
  if (!cut.prologue || cut.prologue.phase !== "done") fail("cut", "the prologue must be marked done");
  if (cut.hooks) fail("cut", "the prologue test hooks are still installed");
  if (!cut.garage) fail("cut", "the garage did not load");
  if (cut.leftovers.length) fail("cut", "plant spaces or prologue props still in the scene: " + cut.leftovers.join(", "));
  if (Math.abs(cut.pose.x) > 50 || Math.abs(cut.pose.z) > 50) fail("cut", "first person is not on the garage map: " + JSON.stringify(cut.pose));
  if (cut.bad.length) fail("cut", "invariants: " + JSON.stringify(cut.bad));
  await g.done();
}

// ---------- 3: resume in each scene ----------
for (const p of phases) {
  const g = await openGame("resume " + p.id);
  // A save in this scene, built by the sim itself and written the way the game writes its campaign save.
  await g.page.evaluate(([id, key]) => {
    const SIM = window.EPIPHANY_SIM;
    let s = SIM.startPrologue(SIM.createInitialState()).state;
    while (SIM.getProloguePhase(s).id !== id) s = SIM.prologueAdvance(s, SIM.getProloguePhase(s).id).state;
    const payload = JSON.parse(window.__EPIPHANY__.save.exportJson());
    payload.sim = JSON.parse(SIM.serializeState(s));
    payload.activeScene = "garage";
    localStorage.setItem(key, JSON.stringify(payload));
  }, [p.id, SAVE_KEY]);
  await g.page.reload({ waitUntil: "domcontentloaded", timeout: 240000 });
  await g.page.waitForFunction(() => window.__EPIPHANY__ && window.__EPIPHANY__.save, null, { timeout: 240000 });
  const ok = await g.page.evaluate(() => window.__EPIPHANY__.save.resumeSaved());
  if (!ok) { fail("resume " + p.id, "resumeSaved refused the save"); await g.done(); continue; }
  let s = null;
  const t0 = Date.now();
  while (Date.now() - t0 < 120000) { s = await g.sample(); if (s.rt && s.rt.phase === p.id && s.rt.space === p.space && (p.space === "car" || !(await g.page.evaluate(() => { const l = window.__EPIPHANY__.getPrologueLoading && window.__EPIPHANY__.getPrologueLoading(); return l && l.active; })))) break; await g.wait(300); }
  if (!(await g.clear())) fail("resume " + p.id, "the loading screen never lifted");
  await g.wait(1500);
  s = await g.sample();
  await g.shot("resume_" + String(phases.indexOf(p) + 1).padStart(2, "0") + "_" + p.id);
  console.log("resume", p.id, JSON.stringify({ phase: s.pro.phase, space: s.rt && s.rt.space, seated: s.rt && s.rt.seated, waitingFor: s.rt && s.rt.waitingFor, word: s.word, hud: s.hudWord }));
  if (!s.rt) fail("resume " + p.id, "the prologue runtime did not start");
  else {
    if (s.rt.phase !== p.id) fail("resume " + p.id, "the runtime is at " + s.rt.phase);
    if (s.rt.space !== p.space) fail("resume " + p.id, "the runtime is in " + s.rt.space + ", table says " + p.space);
    if (s.rt.seated !== p.seated) fail("resume " + p.id, "seated " + s.rt.seated + ", table says " + p.seated);
    if (!s.rt.waitingFor) fail("resume " + p.id, "no gate to wait on");
  }
  if (s.word !== p.word) fail("resume " + p.id, "task word " + s.word + ", table says " + p.word);
  if (s.hudWord && s.hudWord !== p.word) fail("resume " + p.id, "the HUD shows " + s.hudWord);
  if (s.bad.length) fail("resume " + p.id, "invariants: " + JSON.stringify(s.bad));
  await g.done();
}

// ---------- 4: switch off ----------
{
  const g = await openGame("switch off", { prologue: false });
  await g.page.evaluate(() => window.__EPIPHANY__.startNew());
  await g.wait(3000);
  let s = await g.sample();
  if (s.phase !== "discovery" || s.day !== 1 || s.clockMin !== 490) fail("switch off", "a new game must start the discovery Saturday 8:10 AM, got " + JSON.stringify([s.phase, s.day, s.clockMin]));
  if (s.rt) fail("switch off", "the prologue runtime is running");
  // A prologue save, switch off: it loads as the discovery start.
  await g.page.evaluate((key) => {
    const SIM = window.EPIPHANY_SIM;
    SIM.setPrologueEnabled(true);
    let p = SIM.startPrologue(SIM.createInitialState()).state;
    p = SIM.prologueAdvance(p, "lot").state;
    SIM.setPrologueEnabled(false);
    const payload = JSON.parse(window.__EPIPHANY__.save.exportJson());
    payload.sim = JSON.parse(SIM.serializeState(p));
    localStorage.setItem(key, JSON.stringify(payload));
  }, SAVE_KEY);
  await g.page.reload({ waitUntil: "domcontentloaded", timeout: 240000 });
  await g.page.waitForFunction(() => window.__EPIPHANY__ && window.__EPIPHANY__.save, null, { timeout: 240000 });
  await g.page.evaluate(() => window.__EPIPHANY__.save.resumeSaved());
  await g.page.waitForFunction(() => window.__EPIPHANY__.getWorldProbe().scene.glbGarageLoaded, null, { timeout: 180000 }).catch(() => fail("switch off", "the garage never loaded after the resume"));
  if (!(await g.clear())) fail("switch off", "the loading screen never lifted");
  await g.wait(1500);
  s = await g.sample();
  await g.shot("switch_off_prologue_save");
  console.log("switch off save", JSON.stringify({ phase: s.phase, day: s.day, clockMin: s.clockMin, rt: !!s.rt }));
  if (s.phase !== "discovery" || s.day !== 1 || s.clockMin !== 490) fail("switch off", "a prologue save must load as the discovery start, got " + JSON.stringify([s.phase, s.day, s.clockMin]));
  if (s.rt) fail("switch off", "the prologue runtime started from a save with the switch off");
  if (s.bad.length) fail("switch off", "invariants: " + JSON.stringify(s.bad));
  await g.done();
}

console.log(JSON.stringify({ failures }, null, 2));
await browser.close();
process.exit(failures.length ? 1 : 0);
