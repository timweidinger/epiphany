// Proof for the shipping box at the packing station: builds the prototype, passes the dyno, packs it through the
// real Pack button, and photographs the box before packing, mid-close and after. Prints every prop_ship* node
// with its real visibility and world bounds next to what the state says, so a mismatch shows which node is wrong.
// Usage: PLAYWRIGHT_PATH=<playwright module dir> node tools/proofs/ship_box_pack.mjs <baseUrl> <outDir> [prefix]
//   Serve a fresh dist/ first (bash build.sh) on a port you have checked is yours: other agents run servers
//   on nearby ports, and a shared port silently tests their build.
import { createRequire } from "node:module";
import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH);
const BASE = process.argv[2], OUT = process.argv[3], PREFIX = process.argv[4] || "pack";
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const context = await browser.newContext({ viewport: { width: 1280, height: 720 } });
await context.addInitScript(() => localStorage.setItem("epiphany_dev_prologue", "0"));
const page = await context.newPage();
const errs = [];
page.on("pageerror", (e) => errs.push(e.message));
page.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
await page.goto(BASE, { waitUntil: "load", timeout: 180000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 180000 });
await page.evaluate(() => localStorage.removeItem("epiphany_save_v1"));
await page.goto(BASE, { waitUntil: "load", timeout: 180000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 180000 });
await page.evaluate(() => window.__EPIPHANY__.startNew());
await page.waitForFunction(() => window.__EPIPHANY__.getWorldProbe().scene.glbGarageLoaded, null, { timeout: 90000 }).catch(() => {});
const shot = async (name, n) => { for (let i = 0; i < (n || 6); i++) await page.screenshot({ path: path.join(OUT, PREFIX + "_" + name + ".png") }); };
await shot("boot", 20);
const report = async (label) => {
  const r = await page.evaluate(() => {
    const E = window.__EPIPHANY__, p = E.getWorldProbe();
    const nodes = E.findObjects("^prop_ship").map((o) => ({ name: o.name, shown: o.shown, parent: o.parent, min: o.min, max: o.max }));
    return { state: { shipBox: p.expected.shipBox, valveAt: p.expected.valveAt, phase: E.getState().phase }, scene: { shipBox: p.scene.shipBox, shipLid: p.scene.shipLid, lidClosed: p.scene.lidClosed, shipTape: p.scene.shipTape, boxValve: p.scene.boxValve }, nodes };
  });
  console.log("== " + label + "\n" + JSON.stringify(r.state) + "\n" + JSON.stringify(r.scene));
  for (const n of r.nodes) console.log("  " + n.name + " shown=" + n.shown + " parent=" + n.parent + " min=" + JSON.stringify(n.min) + " max=" + JSON.stringify(n.max));
};
for (let i = 1; i <= 20; i++) await page.evaluate((i) => window.__EPIPHANY__.assemblePart(i, 12.0), i);
await page.evaluate(() => window.__EPIPHANY__.setCameraMode("dyno"));
await page.evaluate(() => window.__EPIPHANY__.completeDyno());
await page.evaluate(() => { if (document.exitPointerLock) document.exitPointerLock(); window.__EPIPHANY__.setCameraMode("ship"); });
await shot("1_before", 10);
await report("before packing");
await page.evaluate(() => document.getElementById("btnPackShip").click());
await page.screenshot({ path: path.join(OUT, PREFIX + "_2_closing.png") });
const t0 = Date.now();
while (Date.now() - t0 < 30000) await page.screenshot({ path: path.join(OUT, PREFIX + "_3_packed.png") });
await report("packed");
console.log("errors", JSON.stringify(errs));
await browser.close();
