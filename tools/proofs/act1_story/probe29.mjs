// A player with a garage save sees Resume and Start Fresh; Start Fresh (two clicks) starts the opening in the plant lot.
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const out = process.argv[2], url = "http://127.0.0.1:" + (process.env.EPI_PORT || 8931) + "/index.html";
const b = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader"] });
const page = await b.newPage({ viewport: { width: 1280, height: 720 } });
const errs = []; page.on("pageerror", (e) => errs.push(String(e)));
const wait = (ms) => page.waitForTimeout(ms);
// 1. A garage save, made with the opening switched off.
await page.goto(url); await page.evaluate(() => { localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "0"); });
await page.reload(); await page.waitForSelector("#btnStart:visible", { timeout: 240000 }); await page.click("#btnStart");
for (let i = 0; i < 120 && !(await page.evaluate(() => !!localStorage.getItem("epiphany_save_v1"))); i++) await wait(1000);
await wait(3000);
console.log("garage save:", await page.evaluate(() => window.__EPIPHANY__.getState().phase));
// 2. The default switch (no key) with that save on the title.
await page.evaluate(() => localStorage.removeItem("epiphany_dev_prologue"));
await page.reload(); await page.waitForSelector("#btnContinue:visible", { timeout: 240000 }); await wait(2000);
console.log("buttons:", JSON.stringify(await page.evaluate(() => [...document.querySelectorAll("#titleScreen button")].filter((x) => x.offsetParent).map((x) => x.textContent.trim()))));
await page.screenshot({ path: out + "/title_with_save.png" });
await page.click("#btnStartFresh"); await wait(500); console.log("armed:", await page.evaluate(() => document.getElementById("btnStartFresh").textContent));
await page.click("#btnStartFresh"); await wait(3000); console.log("after second click:", JSON.stringify(await page.evaluate(() => { const E = window.__EPIPHANY__, s = E.getState(); return { phase: s.phase, pro: s.prologue && s.prologue.phase, title: !document.getElementById("titleScreen").classList.contains("hidden") && getComputedStyle(document.getElementById("titleScreen")).display, save: !!localStorage.getItem("epiphany_save_v1") }; })));
for (let i = 0; i < 180; i++) { const v = await page.evaluate(() => { const E = window.__EPIPHANY__; return { phase: E.getState().phase, plant: E.plant && E.plant.isActive(), pro: E.prologue ? E.prologue.view().phase : null }; }); if (v.plant && v.pro) { console.log("after Start Fresh:", JSON.stringify(v)); break; } await wait(1000); }
await wait(6000); await page.screenshot({ path: out + "/after_start_fresh.png" });
console.log("errs", JSON.stringify(errs.slice(0, 5)));
await b.close();
