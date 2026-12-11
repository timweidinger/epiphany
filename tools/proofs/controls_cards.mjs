// Proof: controls are shown on screen, never narrated. In both starts (the prologue, seated in the car until W
// stands the player up, and the plain garage start) the walking card (W A S D, mouse, E) appears about 1 s after the
// player is first on foot, with the keycap sound, and fades after about 6 s; entering the workbench shows the
// smaller bench card once. Fails if any voiced line that names keys or the mouse plays.
// Usage: node tools/proofs/controls_cards.mjs <distDir> [seconds] [shotDir]
import { createRequire } from "node:module"; import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const root = path.resolve(process.argv[2]); const secs = Number(process.argv[3] || 40); const shots = process.argv[4] || "";
const KEY_LINES = /^(hint_keys|hint_click_look|hint_use_|hint_torque$)/;
const server = http.createServer((req, res) => { let rel = decodeURIComponent(req.url.split("?")[0]); if (rel === "/") rel = "/index.html"; const f = path.join(root, rel); if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); } res.writeHead(200, { "Content-Type": f.endsWith(".html") ? "text/html" : f.endsWith(".js") ? "application/javascript" : "application/octet-stream" }); fs.createReadStream(f).pipe(res); });
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox"] });
let failed = false;
for (const mode of ["prologue", "garage"]) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
  const page = await ctx.newPage();
  const errs = []; page.on("pageerror", (e) => errs.push(String(e)));
  // The prologue is on by default; the plain garage start needs it switched off.
  await page.addInitScript((on) => localStorage.setItem("epiphany_dev_prologue", on ? "1" : "0"), mode === "prologue");
  await page.goto("http://127.0.0.1:" + server.address().port + "/index.html" + (mode === "prologue" ? "?discovery=1" : ""), { timeout: 180000 });
  const frames = async (sec) => { const end = Date.now() + sec * 1000; while (Date.now() < end) await page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } }).catch(() => {}); };
  for (let end = Date.now() + 240000; Date.now() < end && !(await page.evaluate(() => document.body.classList.contains("garageReady"))); ) await frames(1);
  await page.click("#btnStart");
  const seen = new Set(); const t0 = Date.now(); let stood = false, card = "", benchDone = mode === "prologue";
  const at = () => ((Date.now() - t0) / 1000).toFixed(1) + "s";
  while (Date.now() - t0 < secs * 1000) {
    await frames(0.4);
    // In the prologue, stand up out of the car seat after 20 s (a movement key steps out).
    if (mode === "prologue" && !stood && Date.now() - t0 > 20000) { stood = true; await page.keyboard.down("w"); await frames(0.5); await page.keyboard.up("w"); console.log(mode, at(), "pressed W to stand"); }
    // In the garage, go to the bench once the walking card has gone.
    if (!benchDone && Date.now() - t0 > 22000) { benchDone = true; await page.evaluate(() => window.__EPIPHANY__.setCameraMode("workbench")); console.log(mode, at(), "entered the workbench"); }
    const r = await page.evaluate(() => { const el = document.getElementById("controlsCard"); return { log: window.__EPIPHANY__.getAudioStats().voiceLog, sfx: window.__EPIPHANY__.getAudioStats().sfxLog, seated: window.__EPIPHANY__.fp.isFocused(),
      card: el.classList.contains("hidden") ? "" : (el.classList.contains("ccSmall") ? "small: " : "large: ") + el.innerText.replace(/\s+/g, " ").trim() }; });
    if (r.card !== card) {
      card = r.card; console.log(mode, at(), card ? "card shown (" + card + "), keycap sound: " + r.sfx.includes("sfx_ui_keycap") : "card gone", "seated:", r.seated);
      if (card && shots) { fs.mkdirSync(shots, { recursive: true }); await frames(0.5); await page.screenshot({ path: path.join(shots, "card_" + mode + "_" + (card.startsWith("small") ? "bench" : "walk") + ".png") }).catch(() => {}); }
    }
    r.log.forEach((k, i) => { const id = i + ":" + k; if (!seen.has(id)) { seen.add(id); const bad = KEY_LINES.test(k); if (bad) failed = true; console.log(mode, at(), "voice", k, bad ? "FAIL: names controls" : "", "seated:", r.seated); } });
  }
  console.log(mode, "shown once per save:", JSON.stringify(await page.evaluate(() => window.__EPIPHANY__.getState().voicedHints)), "errors:", errs);
  if (errs.length) failed = true;
  await ctx.close();
}
console.log(failed ? "FAIL" : "PASS: no voiced line names controls");
await browser.close(); server.close();
process.exit(failed ? 1 : 0);
