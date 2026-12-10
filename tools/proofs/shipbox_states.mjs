// Proof for the shipping box's place in the discovery story: flat on the shelf until box_fetched (beat 37),
// open on the bench after it. Replaces the story table with a short stand-in that has the same shape, builds
// three discovery states through the sim, and prints what the state says next to what the scene draws.
// Writes shipbox_morning.png, shipbox_tested.png and shipbox_fetched.png (packing station camera).
// Usage: PLAYWRIGHT_PATH=<playwright module dir> node tools/proofs/shipbox_states.mjs <baseUrl> <outDir>
//   Serve a fresh dist/ first (bash build.sh) on a port you have checked is yours: other agents run servers
//   on nearby ports, and a shared port silently tests their build.
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH);
const BASE = process.argv[2], OUT = process.argv[3];
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const page = await (await browser.newContext({ viewport: { width: 1600, height: 900 } })).newPage();
const errs = [];
page.on("pageerror", (e) => errs.push(e.message));
page.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
await page.goto(BASE, { waitUntil: "load", timeout: 180000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 180000 });
await page.evaluate(() => window.__EPIPHANY__.startNew());
await page.waitForFunction(() => window.__EPIPHANY__.getWorldProbe().scene.glbGarageLoaded, null, { timeout: 90000 }).catch(() => {});
const stage = (name) => page.evaluate((name) => {
  const SIM = window.EPIPHANY_SIM, E = window.__EPIPHANY__;
  const STEPS = [
    { id: "stub_read", needs: [], min: 2 }, { id: "engine_on", needs: ["stub_read"], min: 1 },
    { id: "idle_done", needs: ["engine_on"], min: 10 }, { id: "cool_down", needs: ["idle_done"], min: 60 },
    { id: "walt_order", needs: ["cool_down"], min: 10 }, { id: "box_opened", needs: ["walt_order"], min: 5 }, { id: "box_fetched", needs: [], min: 1, afterStage: "tested" }];
  const STEP_MAP = Object.fromEntries(STEPS.map((x) => [x.id, x]));
  window.EPIPHANY_ACT1_STORY = { STEPS, STEP_MAP,
    createState: () => ({ version: 1, done: {}, order: [], flags: { doorOpen: false }, altIdx: {} }),
    canDo: (a, id) => (a.done[id] ? { ok: false, reason: "already_done" } : STEP_MAP[id].needs.every((n) => a.done[n]) ? { ok: true } : { ok: false, reason: "needs" }),
    getObjective: (a) => (STEPS.find((x) => !a.done[x.id]) || { id: "" }).id };
  const adv = (s, id) => { const r = SIM.act1Advance(s, id); if (!r.ok) throw new Error(id + ": " + r.reason); return r.state; };
  let s = SIM.startDiscovery(SIM.createInitialState()).state;
  if (name !== "morning") {
    s = SIM.act1SetFlag(s, "doorOpen", true);
    for (const id of ["stub_read", "engine_on", "idle_done", "cool_down"]) s = adv(s, id);
    s = SIM.sleepAndWake(s).state;
    s = adv(s, "walt_order");
    s = SIM.sleepAndWake(s, { until: "parts_delivered" }).state;
    s = adv(s, "box_opened");
    for (let i = 1; i <= 20; i++) s = SIM.installPart(s, i, 12.0).state;
    s = SIM.mountOnDyno(s).state;
    if (name !== "on_dyno") s = SIM.completeDynoNow(s).state;
    if (name === "fetched") s = adv(s, "box_fetched");
  }
  E.setStateForTest(s);
  const p = E.getWorldProbe();
  return { stage: p.expected.prototypeStage, state: p.expected.shipBox, drawn: p.scene.shipBox, lid: p.scene.shipLid, shelfNode: p.scene.shelfShipBox, inv: p.invariants };
}, name);
for (const n of ["morning", "tested", "fetched"]) {
  const r = await stage(n);
  await page.evaluate(() => window.__EPIPHANY__.setCameraMode("ship"));
  for (let i = 0; i < 6; i++) await page.screenshot({ path: OUT + "/shipbox_" + n + ".png" });
  console.log(n, JSON.stringify(r));
}
console.log("errors", JSON.stringify(errs));
await browser.close();
