// Proof for the prologue's space table in game.html (enterPlant): with the prologue switch on, enters each
// prologue space through __EPIPHANY__.plant.enter, reports whether epi-plant's model or the stand-in answered,
// checks that every stand-in anchor and prologue start anchor exists in the mounted space, checks that the garage is hidden while a space is mounted and shown again after plant.exit(), and writes
// space_<id>.png from the space's spawn.
// Usage: PLAYWRIGHT_PATH=<playwright module dir> node tools/proofs/prologue_space_table.mjs <baseUrl> <outDir>
//   Serve a fresh dist/ first (bash build.sh) on a port you have checked is yours: other agents run servers
//   on nearby ports, and a shared port silently tests their build.
import { createRequire } from "node:module";
import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH);
const BASE = process.argv[2], OUT = process.argv[3];
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const context = await browser.newContext({ viewport: { width: 1280, height: 720 } });
await context.addInitScript(() => localStorage.setItem("epiphany_dev_prologue", "1"));
const page = await context.newPage();
const errs = [];
page.on("pageerror", (e) => errs.push(e.message));
page.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
await page.goto(BASE, { waitUntil: "load", timeout: 180000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 180000 });
await page.evaluate(() => window.__EPIPHANY__.startNew());
await page.waitForFunction(() => window.__EPIPHANY__.getWorldProbe().scene.glbGarageLoaded, null, { timeout: 90000 }).catch(() => {});
const frames = async (n, file) => { for (let i = 0; i < n; i++) await page.screenshot({ path: file }); };
await frames(20, path.join(OUT, "space_boot.png"));
const garageShown = () => page.evaluate(() => {
  const s = window.__EPIPHANY__.getScene().scene;
  const g = s.children.filter((c) => !/^plant_/.test(c.name) && c.type !== "PerspectiveCamera");
  return g.some((c) => c.visible);
});
const failures = [];
for (const id of ["plant_lot", "plant_entrance", "plant_floor"]) {
  const r = await page.evaluate(async (id) => {
    const h = await window.__EPIPHANY__.plant.enter(id, { timeOfDay: "night" });
    if (!h) return null;
    // Every anchor the stand-in has and every prologue start anchor in this space must exist in the mounted model.
    const want = new Set(((window.EPIPHANY_PROLOGUE_STANDINS.SPACES[id] || {}).points || []).map((p) => p.name));
    window.EPIPHANY_SIM.PROLOGUE_PHASES.forEach((ph) => { if (ph.startAt && ph.startAt.indexOf(id + "_") === 0) want.add(ph.startAt); });
    const missing = [...want].filter((n) => !h.nodes[n]);
    return { space: h.spaceId, standIn: !!h.standIn, nodes: Object.keys(h.nodes).length, missing, spawn: h.spawn };
  }, id);
  await frames(25, path.join(OUT, "space_" + id + ".png"));
  const during = await garageShown();
  await page.evaluate(() => window.__EPIPHANY__.plant.exit());
  await frames(3, path.join(OUT, "space_boot.png"));
  const after = await garageShown();
  console.log(id, JSON.stringify({ handle: r, garageShownWhileMounted: during, garageShownAfterExit: after }));
  if (!r || r.space !== id) failures.push(id + ": no handle for the space");
  if (r && r.missing.length) failures.push(id + ": missing anchors " + r.missing.join(", "));
  if (during) failures.push(id + ": the garage shows while the space is mounted");
  if (!after) failures.push(id + ": the garage did not come back after exit");
}
console.log(JSON.stringify({ failures, consoleErrors: errs }, null, 2));
await browser.close();
