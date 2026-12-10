// HUD layout audit. Loads every scene state at each viewport in headless Chromium and reports, per state,
// the visible HUD boxes, the words on screen, every pair of boxes that intersect and every box that leaves the viewport.
// CLI: node tools/hud_audit.mjs <distDir> <outDir> [stateRegex] [viewportRegex] [acts]   (writes screenshots and audit.json)
// acts: 5 unlocks every act for the audit; omit it to audit the game as shipped (Act 1 only).
// Used by tests/hud_layout.test.mjs through runAudit().
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);

export const PLAYWRIGHT_PATH = process.env.EPIPHANY_PLAYWRIGHT || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright";
export const CHROMIUM_PATH = process.env.EPIPHANY_CHROMIUM || "/run/current-system/sw/bin/chromium";
export function browserAvailable() {
  return fs.existsSync(PLAYWRIGHT_PATH) && fs.existsSync(CHROMIUM_PATH);
}

const MIME = { ".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".hdr": "application/octet-stream", ".glb": "model/gltf-binary", ".wasm": "application/wasm", ".mp3": "audio/mpeg" };
function serve(root) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      let rel = decodeURIComponent((req.url || "/").split("?")[0]);
      if (rel === "/") rel = "/index.html";
      const full = path.join(root, rel);
      if (!full.startsWith(root) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) { res.writeHead(404); res.end(); return; }
      res.writeHead(200, { "Content-Type": MIME[path.extname(full).toLowerCase()] || "application/octet-stream" });
      fs.createReadStream(full).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => resolve({ server, port: server.address().port }));
  });
}

export const VIEWPORTS = [
  { name: "1280x720", width: 1280, height: 720 },
  { name: "1440x900", width: 1440, height: 900 },
  { name: "1920x1080", width: 1920, height: 1080 },
  { name: "phone844x390", width: 844, height: 390, touch: true },
  { name: "phone390x844", width: 390, height: 844, touch: true },
];

// Each state: async (page) => void, run after a fresh startNew().
const toManufacturing = async (page) => {
  await page.evaluate(() => {
    const E = window.__EPIPHANY__, SIM = window.EPIPHANY_SIM;
    let s = E.getState();
    for (let i = 1; i <= 20; i++) s = SIM.installPart(s, i, 12.0).state;
    s = SIM.completeDynoNow(s).state;
    s = SIM.packAndShipPrototype(s).state;
    s = SIM.sleepAndWake(s).state;
    s = SIM.answerPhone(s).state;
    s = SIM.acceptPilotPO(s).state;
    E.setStateForTest(s);
    E.setMorning(true);
    E.setCameraMode("fp");
  });
};
// The live game ships with only Act 1 unlocked. These states are audited in that mode too ("locked" pass).
export const LOCKED_STATES = /^(g0[1-7]|g1[14568]|g19|g20)_/;
export const STATES = {
  g01_garage_start: async () => {},
  g02_workbench: async (page) => { await page.evaluate(() => window.__EPIPHANY__.setCameraMode("workbench")); },
  g18_workbench_part6: async (page) => { await page.evaluate(() => { const E = window.__EPIPHANY__, SIM = window.EPIPHANY_SIM; let s = E.getState(); for (let i = 1; i <= 5; i++) s = SIM.installPart(s, i, 12.0).state; E.setStateForTest(s); E.setCameraMode("workbench"); }); },
  g03_workbench_exploded: async (page) => { await page.evaluate(() => { const E = window.__EPIPHANY__; E.setCameraMode("workbench"); E.setExploded(true, true); E.inspectPart(4); }); },
  g04_dyno: async (page) => { await page.evaluate(() => { const E = window.__EPIPHANY__, SIM = window.EPIPHANY_SIM; let s = E.getState(); for (let i = 1; i <= 20; i++) s = SIM.installPart(s, i, 12.0).state; E.setStateForTest(s); E.completeDyno(); E.setCameraMode("dyno"); }); },
  g05_ship: async (page) => { await page.evaluate(() => { const E = window.__EPIPHANY__, SIM = window.EPIPHANY_SIM; let s = E.getState(); for (let i = 1; i <= 20; i++) s = SIM.installPart(s, i, 12.0).state; E.setStateForTest(s); E.completeDyno(); E.setCameraMode("ship"); }); },
  g06_phone_ringing: async (page) => { await page.evaluate(() => { const E = window.__EPIPHANY__, SIM = window.EPIPHANY_SIM; let s = E.getState(); for (let i = 1; i <= 20; i++) s = SIM.installPart(s, i, 12.0).state; s = SIM.completeDynoNow(s).state; s = SIM.packAndShipPrototype(s).state; s = SIM.sleepAndWake(s).state; E.setStateForTest(s); E.setMorning(true); E.setCameraMode("phone"); }); },
  g07_phone_call: async (page) => { await page.evaluate(() => { const E = window.__EPIPHANY__, SIM = window.EPIPHANY_SIM; let s = E.getState(); for (let i = 1; i <= 20; i++) s = SIM.installPart(s, i, 12.0).state; s = SIM.completeDynoNow(s).state; s = SIM.packAndShipPrototype(s).state; s = SIM.sleepAndWake(s).state; E.setStateForTest(s); E.setMorning(true); E.setCameraMode("phone"); }); await page.click("#btnAnswerPhone").catch(() => {}); for (let i = 0; i < 6; i++) { await page.click("#btnNextCallLine", { timeout: 800 }).catch(() => {}); await page.waitForTimeout(150); } },
  g08_act2_unlocked: async (page) => { await toManufacturing(page); await page.evaluate(() => { const b = document.getElementById("act2PilotBanner"); if (b) b.classList.remove("hidden"); }); },
  g09_manufacturing: async (page) => { await toManufacturing(page); await page.evaluate(() => { const b = document.getElementById("act2PilotBanner"); if (b) b.classList.add("hidden"); }); },
  g10_milestone_toast: async (page) => { await toManufacturing(page); await page.evaluate(() => { const b = document.getElementById("act2PilotBanner"); if (b) b.classList.add("hidden"); window.__EPIPHANY__.story.checkNow(); }); },
  g11_subtitle: async (page) => { await page.evaluate(() => { const b = document.getElementById("subtitleBar"); b.classList.remove("hidden"); document.getElementById("subSpeaker").textContent = "Narrator"; document.getElementById("subText").textContent = "Midnight. Twenty machined parts on a magnetic tray, one idea, and a garage that smells like cutting oil."; }); },
  g12_console: async (page) => { await toManufacturing(page); await page.evaluate(() => { const b = document.getElementById("act2PilotBanner"); if (b) b.classList.add("hidden"); window.__EPIPHANY__.openConsole("ops"); }); },
  g13_act2_modal: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.openAct2("lot")); },
  g14_save_drawer: async (page) => { await page.evaluate(() => window.__EPIPHANY__.save.openDrawer()); },
  g16_stalled_objective: async (page) => { await page.evaluate(() => { const E = window.__EPIPHANY__; E.setCameraMode("fp"); document.getElementById("subtitleBar").classList.add("hidden"); E.hud.nudgeObjective(); }); },
  g19_pause_sheet: async (page) => { await page.evaluate(() => window.EPIPHANY_FP_SETTINGS.open()); },
  g20_dyno_running: async (page) => { await page.evaluate(() => { const E = window.__EPIPHANY__, SIM = window.EPIPHANY_SIM; let s = E.getState(); for (let i = 1; i <= 20; i++) s = SIM.installPart(s, i, 12.0).state; E.setStateForTest(s); E.setCameraMode("dyno"); }); await page.click("#btnRunDyno").catch(() => {}); await page.waitForTimeout(1500); },
  g15_act1_ending: async (page) => { await toManufacturing(page); await page.evaluate(() => { const b = document.getElementById("navAct1Summary"); if (b) b.click(); }); },
  d01_depot_lot: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.depotLot.enter()); await page.waitForTimeout(2500); },
  d02_depot_negotiate: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.depotLot.enter()); await page.waitForTimeout(2500); await page.evaluate(() => { const api = window.__EPIPHANY__.depotLot.api(); const fn = api && api.openCandidateCard; if (fn) { const st = window.__EPIPHANY__.getState(); const pool = (st.act2 && st.act2.dailyPool) || []; if (pool[0]) fn.call(api, pool[0].id); } }); await page.waitForTimeout(400); },
  p01_pitch_room: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.pitchRoom.enter("great_lakes_angels")); await page.waitForTimeout(3000); },
  f01_factory_floor: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.factory.enter()); await page.waitForTimeout(3500); },
  f02_factory_megaline: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.factory.enter()); await page.waitForTimeout(2500); await page.click("#fPresetMega", { timeout: 1500 }).catch(() => {}); await page.waitForTimeout(2500); },
  f03_factory_blueprint: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.factory.enter()); await page.waitForTimeout(2500); await page.click("#fToggleBlueprint", { timeout: 1500 }).catch(() => {}); await page.waitForTimeout(1200); },
  f07_factory_heatmap: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.factory.enter()); await page.waitForTimeout(2500); await page.evaluate(() => window.__EPIPHANY__.factory.api().setHeatmapEnabled(true)); await page.waitForTimeout(900); },
  f08_factory_inspector: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.factory.enter()); await page.waitForTimeout(2500); await page.evaluate(() => { const api = window.__EPIPHANY__.factory.api(); const st = api.getFactoryState ? api.getFactoryState() : null; const m = st && Object.values(st.machines).find((x) => x.type === "cnc_mill"); if (m) api.selectMachineAt(m.x, m.z !== undefined ? m.z : m.y); }); await page.waitForTimeout(600); },
  f04_oem_supply: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.factory.enter()); await page.waitForTimeout(2500); await page.evaluate(() => window.__EPIPHANY__.oem.open("supply")); await page.waitForTimeout(600); },
  f05_oem_org: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.factory.enter()); await page.waitForTimeout(2500); await page.evaluate(() => window.__EPIPHANY__.org.open()); await page.waitForTimeout(600); },
  f06_oem_plants_globe: async (page) => { await toManufacturing(page); await page.evaluate(() => window.__EPIPHANY__.factory.enter()); await page.waitForTimeout(2500); await page.evaluate(() => window.__EPIPHANY__.plants.open()); await page.waitForTimeout(2500); },
};

// Generic visual-box audit, run in the page. Works on any build.
export function auditInPage() {
  const vw = window.innerWidth, vh = window.innerHeight;
  const SKIP = new Set(["SCRIPT", "STYLE", "CANVAS", "LINK", "TEMPLATE"]);
  function vis(el) {
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity) < 0.05) return null;
    return cs;
  }
  function painted(cs) {
    const bg = cs.backgroundColor;
    const hasBg = bg && bg !== "transparent" && !/rgba\(\s*\d+,\s*\d+,\s*\d+,\s*0\s*\)/.test(bg);
    const hasImg = cs.backgroundImage && cs.backgroundImage !== "none";
    const hasBorder = parseFloat(cs.borderTopWidth) > 0 && cs.borderTopStyle !== "none";
    return hasBg || hasImg || hasBorder;
  }
  function ownText(el) {
    for (const n of el.childNodes) if (n.nodeType === 3 && n.textContent.trim()) return true;
    return false;
  }
  const atoms = [];
  let backdrop = null;
  function scrolls(el, cs) {
    const oy = cs.overflowY, ox = cs.overflowX;
    return ((oy === "auto" || oy === "scroll") && el.scrollHeight > el.clientHeight + 1) || ((ox === "auto" || ox === "scroll") && el.scrollWidth > el.clientWidth + 1);
  }
  function walk(el) {
    if (SKIP.has(el.tagName) || el.id === "canvasWrap" || el.id === "epiTip") return;
    const cs = vis(el);
    if (!cs) return;
    const r = el.getBoundingClientRect();
    const isScroll = scrolls(el, cs);
    const isBox = isScroll || painted(cs) || ownText(el) || ["BUTTON", "INPUT", "KBD", "SVG", "svg", "IMG"].includes(el.tagName);
    if (isBox && r.width > 1 && r.height > 1) {
      const coversAll = r.width >= vw * 0.95 && r.height >= vh * 0.95;
      if (coversAll && painted(cs) && !isScroll) {
        backdrop = { el };
        atoms.length = 0; // everything painted before is under the backdrop
        for (const c of el.children) walk(c);
        return;
      }
      atoms.push({ el, r, hscroll: el.scrollWidth > el.clientWidth + 1 && (cs.overflowX === "auto" || cs.overflowX === "scroll") });
      return;
    }
    for (const c of el.children) walk(c);
  }
  for (const c of document.body.children) walk(c);
  // Words a player can actually read: visible text nodes with a real font size.
  function visibleWords(el) {
    let n = 0;
    const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    while (tw.nextNode()) {
      const t = tw.currentNode.textContent.trim();
      if (!t) continue;
      let p = tw.currentNode.parentElement, ok = true;
      for (let q = p; q && q !== el.parentElement; q = q.parentElement) {
        const c = getComputedStyle(q);
        if (c.display === "none" || c.visibility === "hidden" || parseFloat(c.fontSize) < 2) { ok = false; break; }
      }
      if (ok) n += t.split(/\s+/).filter(Boolean).length;
    }
    return n;
  }
  const name = (el) => (el.id ? "#" + el.id : "") + (el.className && typeof el.className === "string" ? "." + el.className.trim().split(/\s+/).slice(0, 2).join(".") : "") || el.tagName.toLowerCase();
  const out = atoms.map((a) => ({
    name: name(a.el),
    rect: [Math.round(a.r.left), Math.round(a.r.top), Math.round(a.r.width), Math.round(a.r.height)],
    words: visibleWords(a.el),
    text: (a.el.innerText || "").trim().replace(/\s+/g, " ").slice(0, 160),
  }));
  const overlaps = [], clipped = [];
  for (let i = 0; i < atoms.length; i++) {
    const a = atoms[i].r;
    if (atoms[i].hscroll) clipped.push(out[i].name + " scrolls sideways");
    if (a.left < -1 || a.top < -1 || a.right > vw + 1 || a.bottom > vh + 1) clipped.push(out[i].name + " " + JSON.stringify(out[i].rect));
    for (let j = i + 1; j < atoms.length; j++) {
      const b = atoms[j].r;
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (w > 2 && h > 2) overlaps.push(out[i].name + " x " + out[j].name + " (" + Math.round(w) + "x" + Math.round(h) + ")");
    }
  }
  return { viewport: [vw, vh], backdrop: backdrop ? name(backdrop.el) : null, atoms: out, words: out.reduce((s, a) => s + a.words, 0), overlaps, clipped };
}

// Runs the audit. opts: { dist, out (optional screenshot dir), stateFilter, viewportFilter, log }.
// Returns { "<state>@<viewport>": { atoms, words, overlaps, clipped, ... } } plus "__errors": [page errors].
export async function runAudit(opts) {
  const { chromium } = require(PLAYWRIGHT_PATH);
  const log = opts.log || (() => {});
  if (opts.out) fs.mkdirSync(opts.out, { recursive: true });
  const { server, port } = await serve(path.resolve(opts.dist));
  const browser = await chromium.launch({ executablePath: CHROMIUM_PATH, headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
  const report = { __errors: [] };
  try {
    for (const vp of VIEWPORTS) {
      if (opts.viewportFilter && !opts.viewportFilter.test(vp.name)) continue;
      const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, deviceScaleFactor: 1, hasTouch: !!vp.touch, isMobile: !!vp.touch });
      const page = await ctx.newPage();
      if (opts.acts) await page.addInitScript((n) => { try { localStorage.setItem("epiphany_dev_acts", String(n)); } catch (_) {} }, opts.acts);
      page.on("pageerror", (e) => { report.__errors.push(vp.name + ": " + e.message); log("[PAGEERROR] " + vp.name + " " + e.message); });
      await page.goto("http://127.0.0.1:" + port + "/index.html", { waitUntil: "load", timeout: 120000 });
      await page.waitForFunction(() => { const a = window.__EPIPHANY__; if (!a || !a.getGlbStatus) return false; const g = a.getGlbStatus(); return g.garage && g.thermolock; }, null, { timeout: 180000 });
      // The loading screen lifts on a rendered frame, and headless Chromium renders only when asked: draw until it has.
      for (const end = Date.now() + 180000; Date.now() < end;) {
        if (await page.evaluate(() => !window.__EPIPHANY__.isGarageReady || window.__EPIPHANY__.isGarageReady())) break;
        await page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } }).catch(() => {});
      }
      for (const [sname, fn] of Object.entries(STATES)) {
        if (opts.stateFilter && !opts.stateFilter.test(sname)) continue;
        const key = sname + "@" + vp.name;
        try {
          await page.evaluate(() => {
            const E = window.__EPIPHANY__;
            try { if (E.oem.isOpen()) E.oem.close(); } catch (_) {}
            if (E.factory.isActive()) E.factory.exit();
            if (E.depotLot.isActive()) E.depotLot.exit();
            if (E.pitchRoom.isActive()) E.pitchRoom.exit();
            E.closeConsole(); E.closeAct2(); E.save.closeDrawer(); if (window.EPIPHANY_FP_SETTINGS) window.EPIPHANY_FP_SETTINGS.close();
            try { const acts = localStorage.getItem("epiphany_dev_acts"); localStorage.clear(); if (acts) localStorage.setItem("epiphany_dev_acts", acts); } catch (_) {}
            E.startNew();
            E.setMorning(false);
            if (window.EPI_HUD) window.EPI_HUD.setIdleFade(false);
          });
          await page.waitForTimeout(400);
          await fn(page);
          await page.mouse.move(3, Math.round(vp.height * 0.6));
          await page.waitForTimeout(600);
          const res = await page.evaluate(auditInPage);
          report[key] = res;
          if (opts.out) await page.screenshot({ path: path.join(opts.out, sname + "_" + vp.name + ".png"), type: "png" });
          log(key + ": boxes=" + res.atoms.length + " words=" + res.words + " overlaps=" + res.overlaps.length + " clipped=" + res.clipped.length + (res.backdrop ? " dialog=" + res.backdrop : ""));
        } catch (e) {
          report.__errors.push(key + ": " + e.message.split("\n")[0]);
          log("FAIL " + key + ": " + e.message.split("\n")[0]);
        }
      }
      await ctx.close();
    }
  } finally {
    await browser.close();
    server.close();
  }
  if (opts.out) fs.writeFileSync(path.join(opts.out, "audit.json"), JSON.stringify(report, null, 1));
  return report;
}

if (process.argv[1] && process.argv[1].endsWith("hud_audit.mjs")) {
  runAudit({
    dist: process.argv[2],
    out: process.argv[3],
    stateFilter: process.argv[4] ? new RegExp(process.argv[4]) : null,
    viewportFilter: process.argv[5] ? new RegExp(process.argv[5]) : null,
    acts: process.argv[6] ? Number(process.argv[6]) : 0,
    log: (m) => console.log(m)
  }).catch((e) => { console.error(e); process.exit(1); });
}
