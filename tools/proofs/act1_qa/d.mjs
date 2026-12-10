// Persistent-session driver. Connects to the long-lived Vulkan Chromium over CDP and runs a JS body.
// Usage: node tools/proofs/act1_qa/d.mjs <body.js | -e "code">   (body sees: page, ctx, browser, shot, sleep, S, log)
import fs from "node:fs"; import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH);
const OUT = process.env.QA_OUT || "proof_out";
const browser = await chromium.connectOverCDP("http://127.0.0.1:" + (process.env.QA_PORT || 9347));
const ctx = browser.contexts()[0];
let page = ctx.pages().find(p => !p.url().startsWith("devtools")) || await ctx.newPage();
await page.setViewportSize({ width: +(process.env.QA_W || 1600), height: +(process.env.QA_H || 900) });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const shot = async (name, opts = {}) => { const p = `${OUT}/${name}.png`; await page.screenshot({ path: p, timeout: 120000, ...opts }); console.log("shot", p); return p; };
const S = () => page.evaluate(() => { try { return JSON.parse(localStorage.getItem(Object.keys(localStorage).find(k => /epiphany/i.test(k)) || "") || "null"); } catch (e) { return String(e); } });
const log = (...a) => console.log(...a.map(x => typeof x === "string" ? x : JSON.stringify(x)));
const H = {
  // real mouse drag-look: dx,dy in pixels
  look: async (dx, dy, steps = 12) => { const cx = 800, cy = 520; await page.mouse.move(cx, cy); await page.mouse.down(); for (let i = 1; i <= steps; i++) { await page.mouse.move(cx + dx * i / steps, cy + dy * i / steps); await sleep(16); } await page.mouse.up(); await sleep(120); },
  walk: async (key, ms) => { await page.keyboard.down(key); await sleep(ms); await page.keyboard.up(key); await sleep(150); },
  hud: async () => { if (!(await page.evaluate(() => !!window.__qaHud))) await page.addScriptTag({ path: "tools/proofs/act1_qa/hud.js" }); return page.evaluate(() => window.__qaHud()); },
  state: () => page.evaluate(() => { const raw = localStorage.getItem("epiphany_save_v1"); try { return JSON.parse(raw); } catch (e) { return raw && raw.slice(0, 200); } }),
  strip: async (name, n, gapMs) => { const out = []; for (let i = 0; i < n; i++) { out.push(await shot(name + "_f" + String(i).padStart(2, "0"))); await sleep(gapMs); } return out; },
  // screencast frames over CDP for ms, keep n evenly spaced frames as <name>_cNN.jpg
  cast: async (name, ms, n = 6, during) => { const cdp = await ctx.newCDPSession(page); const frames = []; cdp.on("Page.screencastFrame", f => { frames.push([Date.now(), f.data]); cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }).catch(() => {}); });
    await cdp.send("Page.startScreencast", { format: "jpeg", quality: 85, everyNthFrame: 1 }); const t0 = Date.now(); if (during) await during(); await sleep(Math.max(0, ms - (Date.now() - t0))); await cdp.send("Page.stopScreencast"); await cdp.detach();
    const out = []; const k = Math.min(n, frames.length); for (let i = 0; i < k; i++) { const f = frames[Math.round(i * (frames.length - 1) / Math.max(1, k - 1))]; const p = `${OUT}/${name}_c${String(i).padStart(2, "0")}.jpg`; fs.writeFileSync(p, Buffer.from(f[1], "base64")); out.push(p); }
    console.log("cast", name, "frames", frames.length, "in", Date.now() - t0, "ms; kept", k); return out; },
  // centroid of the largest blob of pixels matching a color test (string body using r,g,b) in the current frame
  findColor: async (test, region) => { const b64 = (await page.screenshot(region ? { clip: region } : {})).toString("base64"); const r = await page.evaluate(async ({ b64, test }) => { const img = await createImageBitmap(await (await fetch("data:image/png;base64," + b64)).blob()); const c = new OffscreenCanvas(img.width, img.height); const g = c.getContext("2d"); g.drawImage(img, 0, 0); const d = g.getImageData(0, 0, img.width, img.height).data; const f = new Function("r", "g", "b", "return " + test); let sx = 0, sy = 0, n = 0; for (let y = 0; y < img.height; y += 2) for (let x = 0; x < img.width; x += 2) { const i = (y * img.width + x) * 4; if (f(d[i], d[i + 1], d[i + 2])) { sx += x; sy += y; n++; } } return n ? { x: sx / n, y: sy / n, n } : null; }, { b64, test }); if (r && region) { r.x += region.x; r.y += region.y; } return r; },
};
// Under pointer lock the canvas takes every click; release it first, as a player pressing Esc would.
const rawClick = page.click.bind(page);
page.click = async (sel, opts) => {
  await page.evaluate(() => document.pointerLockElement && document.exitPointerLock()).catch(() => {});
  // The slim HUD hides the station nav; tests reach stations through the hidden buttons as a shortcut for walking up and pressing E.
  if (/^#nav/.test(sel) && await page.evaluate(s => { const e = document.querySelector(s); return !!e && e.offsetParent === null; }, sel)) {
    await page.evaluate(() => { const r = document.getElementById("fpResume"); if (r && r.offsetParent !== null) r.click(); });
    return page.evaluate(s => document.querySelector(s).click(), sel);
  }
  return rawClick(sel, opts);
};
const body = process.argv[2] === "-e" ? process.argv[3] : fs.readFileSync(process.argv[2], "utf8");
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
try { await new AsyncFunction("page", "ctx", "browser", "shot", "sleep", "S", "log", "fs", "H", body)(page, ctx, browser, shot, sleep, S, log, fs, H); }
catch (e) { console.log("ERR", e.stack || e); }
await browser.close(); // disconnects only
process.exit(0);
