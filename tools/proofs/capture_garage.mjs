import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("/home/tim/projects/nearest-neighbors-models/node_modules/playwright");

const DIST_DIR = process.env.DIST_DIR;
const RAW_DIR = process.env.RAW_DIR;
fs.mkdirSync(RAW_DIR, { recursive: true });

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".hdr": "application/octet-stream",
  ".glb": "model/gltf-binary",
  ".wasm": "application/wasm",
  ".mp3": "audio/mpeg",
  ".wav": "audio/wav",
  ".svg": "image/svg+xml",
};

function startStaticServer(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = (req.url || "/").split("?")[0];
      let rel = decodeURIComponent(cleanUrl);
      if (rel === "/") rel = "/index.html";
      const fullPath = path.join(rootDir, rel);
      if (!fullPath.startsWith(rootDir) || !fs.existsSync(fullPath) || fs.statSync(fullPath).isDirectory()) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const ext = path.extname(fullPath).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      fs.createReadStream(fullPath).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
  });
}

const FRAMELESS_CSS = `
  body > *:not(#canvasWrap),
  body > *:not(#canvasWrap) *,
  #canvasWrap > *:not(canvas),
  #crosshair, .crosshair, #fCrosshair, .fCross, #dlCrosshair,
  #interactPrompt, #dlPrompt, #factoryHud, #dlHudRoot, #prHudRoot,
  #hud, #titleScreen, #subtitleBar, #pathTraceBadge, #ptHud, #fPtHud, #prPtHud, #dlPtHud, #dlPathTraceBtn {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    width: 0 !important;
    height: 0 !important;
    border: 0 !important;
    box-shadow: none !important;
  }
  #canvasWrap, #canvasWrap > canvas {
    display: block !important;
    visibility: visible !important;
    opacity: 1 !important;
    position: fixed !important;
    inset: 0 !important;
    width: 1280px !important;
    height: 854px !important;
  }
`;

async function enforceFrameless(page) {
  await page.evaluate((css) => {
    let el = document.getElementById("__turingFramelessStyle");
    if (!el) {
      el = document.createElement("style");
      el.id = "__turingFramelessStyle";
      el.textContent = css;
    }
    document.head.appendChild(el);
    const selectors = [
      "#crosshair", ".crosshair", "#fCrosshair", ".fCross", "#dlCrosshair",
      "#interactPrompt", "#dlPrompt", "#pathTraceBadge", "#ptHud", "#fPtHud", "#prPtHud", "#dlPtHud", "#dlPathTraceBtn",
    ];
    for (const sel of selectors) {
      document.querySelectorAll(sel).forEach((n) => {
        n.style.setProperty("display", "none", "important");
        n.style.setProperty("opacity", "0", "important");
        n.style.setProperty("visibility", "hidden", "important");
      });
    }
    const leaked = [];
    for (const child of Array.from(document.body.children)) {
      if (child.id === "canvasWrap" || child.tagName === "SCRIPT" || child.tagName === "STYLE") continue;
      const cs = window.getComputedStyle(child);
      if (cs.display !== "none" && cs.visibility !== "hidden" && parseFloat(cs.opacity) > 0) {
        leaked.push(child.id || child.className || child.tagName);
      }
    }
    if (leaked.length > 0) {
      throw new Error("HUD leak detected: " + leaked.join(", "));
    }
  }, FRAMELESS_CSS);
}

async function waitFrames(page, n = 12) {
  await page.evaluate((count) => new Promise((resolve) => {
    let i = 0;
    function step() {
      if (++i >= count) resolve();
      else requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }), n);
}

async function setOpticalFocus(page, dist, aperture = 1.25) {
  await page.evaluate(({ dist, aperture }) => {
    window.__focusOverride = { dist, aperture };
    if (window.__activeLookdevPipe) {
      window.__activeLookdevPipe.setFocusImmediate(dist, aperture);
    }
  }, { dist, aperture });
}

async function waitForLookdevAndIbl(page, sceneLabel, expectedPreset) {
  await page.waitForFunction((preset) => {
    const ld = window.__epiphanyLookdev;
    if (!ld) return false;
    if (preset && ld.preset !== preset) return false;
    return (
      ld.photoIblLoaded === true &&
      ld.trueHdrIbl === true &&
      ld.ssaoEnabled === true &&
      ld.ssaoBilateralReady === true &&
      ld.ssrEnabled === true &&
      ld.pcssInstalled === true &&
      ld.dofEnabled === true &&
      ld.msaaSamples >= 4
    );
  }, expectedPreset, { timeout: 30000 });
  const info = await page.evaluate(() => ({
    lookdev: window.__epiphanyLookdev,
    bloomThreshold: window.__activeLookdevPipe?.bloomPass?.threshold ?? null,
    bloomStrength: window.__activeLookdevPipe?.bloomPass?.strength ?? null,
  }));
  console.log(`[LOOKDEV+R14 ${sceneLabel}]`, JSON.stringify(info));
  return info;
}

async function captureRaster(page, num, label) {
  const filename = `shot_${String(num).padStart(2, "0")}.png`;
  const outPath = path.join(RAW_DIR, filename);
  await enforceFrameless(page);
  await waitFrames(page, 12);
  const ld = await page.evaluate(() => window.__epiphanyLookdev);
  await page.screenshot({ path: outPath, type: "png" });
  console.log(`Captured ${filename} [RASTER]: ${label} | focus=${ld?.focusDistance}m ap=${ld?.apertureRange} hdr=${ld?.trueHdrIbl} ibl=${ld?.photoIblLoaded} ssao=${ld?.ssaoEnabled} bilateral=${ld?.ssaoBilateralReady} ssr=${ld?.ssrEnabled} pcss=${ld?.pcssInstalled} dof=${ld?.dofEnabled} msaa=${ld?.msaaSamples}`);
}

async function enablePathTracer(page, expectedScene, spp) {
  const res = await page.evaluate(async ({ spp }) => {
    const pt = window.__epiphanyPathTracer;
    if (!pt) throw new Error("window.__epiphanyPathTracer missing!");
    pt.setDenoise(true);
    pt.setMaxSamples(spp);
    await pt.enable();
    return { activeScene: pt.getActiveScene(), status: pt.getStatus() };
  }, { spp });
  console.log(`[PATHTRACER ${expectedScene.toUpperCase()} ENABLED]`, JSON.stringify(res));
  if (res.activeScene !== expectedScene) {
    throw new Error(`Expected activeScene === "${expectedScene}", got "${res.activeScene}"`);
  }
  await enforceFrameless(page);
  return res;
}

async function renderAndCapturePathTraced(page, num, sceneTag, label, spp) {
  const t0 = Date.now();
  await waitFrames(page, 3);
  const st = await page.evaluate(async (n) => {
    const pt = window.__epiphanyPathTracer;
    pt.setDenoise(true);
    pt.setMaxSamples(n);
    return await pt.renderSamples(n, { denoise: true });
  }, spp);
  await enforceFrameless(page);
  await waitFrames(page, 2);
  const filename = `shot_${String(num).padStart(2, "0")}.png`;
  await page.screenshot({ path: path.join(RAW_DIR, filename), type: "png", timeout: 180000 });
  const wallSec = ((Date.now() - t0) / 1000).toFixed(1);
  console.log(`Captured ${filename} [GPU PATH TRACED ${sceneTag}]: ${label} | samples=${st.samples} denoise=${st.denoiseEnabled} bounces=${st.bounces} transmissive=${st.transmissiveBounces} hdrEv=${st.hdrEvRange} wall=${wallSec}s`);
}

function dist3(a, b) {
  return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
}

async function main() {
  const runT0 = Date.now();
  const { server, port } = await startStaticServer(DIST_DIR);
  const url = `http://127.0.0.1:${port}/index.html`;
  console.log(`Serving ${DIST_DIR} at ${url}`);

  const consoleErrors = [];
  const pageErrors = [];
  const failedRequests = [];

  const browser = await chromium.launch({
    executablePath: "/run/current-system/sw/bin/chromium",
    headless: true,
    args: [
      "--use-gl=angle",
      "--use-angle=vulkan",
      "--enable-features=Vulkan",
      "--ignore-gpu-blocklist",
      "--no-sandbox",
      "--disable-dev-shm-usage",
    ],
  });

  try {
    const context = await browser.newContext({
      viewport: { width: 1280, height: 854 },
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();

    // startNew() below must open in the garage, not the prologue
    await page.addInitScript(() => { try { localStorage.setItem("epiphany_dev_prologue", "0"); } catch (e) {} });
    await page.addInitScript(() => {
      let _ldApi = null;
      window.__focusOverride = null;
      window.__activeLookdevPipe = null;
      Object.defineProperty(window, "EPIPHANY_LOOKDEV", {
        configurable: true,
        enumerable: true,
        get() { return _ldApi; },
        set(val) {
          if (val && typeof val.createCameraOpticsPipeline === "function") {
            const origCreate = val.createCameraOpticsPipeline.bind(val);
            val.createCameraOpticsPipeline = function (opts) {
              const pipe = origCreate(opts);
              if (!pipe) return pipe;
              const origRender = pipe.render.bind(pipe);
              const origSetFocus = pipe.setFocus.bind(pipe);
              pipe.setFocus = function (d, a) {
                if (window.__focusOverride) {
                  return pipe.setFocusImmediate(window.__focusOverride.dist, window.__focusOverride.aperture);
                }
                return origSetFocus(d, a);
              };
              pipe.render = function (dt, elapsed) {
                if (window.__focusOverride) {
                  pipe.setFocusImmediate(window.__focusOverride.dist, window.__focusOverride.aperture);
                }
                return origRender(dt, elapsed);
              };
              window.__activeLookdevPipe = pipe;
              return pipe;
            };
          }
          _ldApi = val;
        },
      });
    });

    page.on("pageerror", (err) => {
      pageErrors.push(err.message);
      console.error("[PAGEERROR]", err.message);
    });
    page.on("console", (msg) => {
      if (msg.type() === "error") {
        consoleErrors.push(msg.text());
        console.error("[CONSOLE ERROR]", msg.text());
      }
    });
    page.on("requestfailed", (req) => {
      const msg = `${req.url()} (${req.failure()?.errorText || "failed"})`;
      failedRequests.push(msg);
      console.error("[REQUEST FAILED]", msg);
    });
    page.on("response", (res) => {
      if (res.status() >= 400 && !res.url().endsWith("/favicon.ico")) {
        const msg = `${res.status()} ${res.url()}`;
        failedRequests.push(msg);
        console.error("[HTTP ERROR]", msg);
      }
    });

    await page.goto(url, { waitUntil: "networkidle", timeout: 60000 });

    const threeRev = await page.evaluate(() => (window.THREE ? String(window.THREE.REVISION) : null));
    console.log(`[THREE.REVISION] ${threeRev}`);
    if (threeRev !== "187") {
      throw new Error(`Expected THREE.REVISION === "187", got "${threeRev}"`);
    }

    await page.waitForFunction((needShell) => {
      const api = window.__EPIPHANY__;
      if (!api || !api.getGlbStatus) return false;
      const g = api.getGlbStatus();
      return g.garage && g.garageLightMap && g.thermolock && (!needShell || g.garageShell);
    }, process.env.NEED_SHELL === "1", { timeout: 90000 });

    const glbStatus = await page.evaluate(() => window.__EPIPHANY__.getGlbStatus());
    console.log("[GLB STATUS]", JSON.stringify(glbStatus));

    await page.evaluate(() => {
      window.__EPIPHANY__.startNew();
      window.__EPIPHANY__.setMorning(false);
    });
    await enforceFrameless(page);
    await waitForLookdevAndIbl(page, "Act1_Garage", "garage");
    await page.waitForTimeout(500);

    // Shots: [name, position, look-at]. "t" shots are the playtester's four blind-test cameras; "p" shots are
    // places a player can stand (eye height 1.6 m). t1 to t4 and p7 follow the sedan layout (garage_world.js LAYOUT).
    const SHOTS = [
      ["t1_dyno_hero", [-0.05, 1.21, -1.68], [-0.07, 1.03, -2.36]],
      ["t2_dyno_macro", [0.18, 1.13, -1.94], [0.04, 1.06, -2.36]],
      ["t3_car_bay_wide", [0.0, 1.44, -1.70], [-2.2, 0.86, -0.9]],
      ["t4_engine_bay", [-0.62, 1.38, -1.80], [-2.05, 0.78, -1.30]],
      ["p1_back_wall", [0.9, 1.6, 0.6], [-0.4, 1.3, -3.15]],
      ["p2_left_wall_window", [0.9, 1.6, 1.4], [-3.4, 1.5, 0.6]],
      ["p3_house_door", [0.6, 1.6, 0.4], [3.4, 1.15, 0.8]],
      ["p4_garage_door", [0.4, 1.6, -1.4], [0.0, 1.2, 3.15]],
      ["p5_floor", [1.2, 1.6, 0.6], [-0.6, 0.0, -0.8]],
      ["p6_ceiling", [1.4, 1.6, 1.4], [-0.4, 3.0, -1.4]],
      ["p7_wall_close", [-2.2, 1.5, -2.5], [-2.9, 1.3, -3.15]],
      ["p8_door_hardware", [-1.4, 1.6, 2.0], [-2.5, 2.0, 3.1]],
      ["p9_driver_mirror", [-3.0, 1.45, -1.35], [-2.55, 1.05, -0.78]],
      ["p10_driver_seat", [-2.02, 1.19, 0.13], [-2.02, 0.97, -0.80]],
      ["p11_cluster", [-2.02, 1.19, 0.13], [-2.02, 0.885, -0.675]],
      ["p12_breaker", [-2.55, 1.6, -2.1], [-3.05, 1.35, -3.15]],
      ["p14_prop_rod", [-0.5, 1.35, -2.2], [-1.10, 0.85, -1.80]],
      ["p15_ceiling_fixtures", [0.6, 1.6, 2.2], [-0.2, 2.55, -0.6]],
      ["p13_shelf_flat_boxes", [2.05, 1.25, -1.45], [2.80, 0.45, -2.50]],
      ["p16_ship_box", [1.80, 1.62, -1.62], [1.86, 0.95, -2.50]],
      ["p17_ship_box_close", [1.45, 1.22, -2.02], [1.90, 0.99, -2.47]],
      ["p18_shelf_cartons_close", [2.55, 0.95, -2.0], [2.74, 0.45, -2.55]],
      ["p24_car_paint_side", [0.6, 1.3, 1.2], [-1.6, 0.7, -0.8]],
      ["p25_car_paint_front", [-0.2, 1.55, -1.75], [-2.0, 0.75, -0.6]],
      ["p20_bills", [1.95, 1.45, -2.05], [2.13, 0.90, -2.46]],
      ["p21_calendar_phone", [-0.45, 1.6, -2.25], [-0.50, 1.55, -3.12]],
      ["p22_family_photo", [2.45, 1.30, -1.75], [2.78, 0.98, -2.45]],
      ["p23_door_wedge", [0.6, 1.3, 1.2], [-1.6, 0.7, -0.8]],
      ["p19_ceiling_paint", [0.3, 1.6, -0.4], [-0.85, 2.55, -1.95]],
    ];
    const ONLY = (process.env.ONLY || "").split(",").filter(Boolean);
    const MODES = (process.env.MODES || "raster,pt").split(",");
    const SPP = Number(process.env.SPP || 96);
    const PREFIX = process.env.PREFIX || "";
    const shots = SHOTS.filter((s) => ONLY.length === 0 || ONLY.some((o) => s[0].startsWith(o)));
    const setCam = (pos, look) => page.evaluate(({ pos, look }) => { window.__EPIPHANY__.setCustomCamera(pos[0], pos[1], pos[2], look[0], look[1], look[2]); }, { pos, look });
    if (process.env.MORNING === "1") await page.evaluate(() => window.__EPIPHANY__.setMorning(true));
    console.log("[GARAGE WORLD]", JSON.stringify(await page.evaluate(() => (window.EPIPHANY_GARAGE_WORLD ? window.EPIPHANY_GARAGE_WORLD.getStatus() : null))));
    // PRE_EVAL: a JS file evaluated in the page after the camera mode is set and before the shots (experiments, probes)
    if (process.env.PRE_EVAL) console.log("[PRE_EVAL]", JSON.stringify(await page.evaluate(fs.readFileSync(process.env.PRE_EVAL, "utf8"))));
    if (MODES.includes("raster")) {
      for (const [name, pos, look] of shots) {
        await setCam(pos, look);
        await page.waitForTimeout(1500);
        await enforceFrameless(page);
        await waitFrames(page, 12);
        await page.screenshot({ path: path.join(RAW_DIR, `${PREFIX}${name}_raster.png`), type: "png" });
        console.log("captured", name, "raster");
      }
    }
    if (MODES.includes("pt")) {
      await enablePathTracer(page, "garage", SPP);
      for (const [name, pos, look] of shots) {
        await setCam(pos, look);
        await waitFrames(page, 3);
        await page.evaluate(async (n) => { const pt = window.__epiphanyPathTracer; pt.setDenoise(true); pt.setMaxSamples(n); return await pt.renderSamples(n, { denoise: true }); }, SPP);
        await enforceFrameless(page);
        await waitFrames(page, 2);
        await page.screenshot({ path: path.join(RAW_DIR, `${PREFIX}${name}_pt.png`), type: "png", timeout: 180000 });
        console.log("captured", name, "pt");
      }
      if (process.env.EVAL_FILE) console.log("[EVAL]", JSON.stringify(await page.evaluate(fs.readFileSync(process.env.EVAL_FILE, "utf8"))));
      await page.evaluate(() => { if (window.__epiphanyPathTracer) window.__epiphanyPathTracer.disable(); });
    }
    await page.evaluate(() => { window.__focusOverride = null; window.__EPIPHANY__.clearCustomCamera(); });
    if (process.env.TEARDOWN === "1") {
      // Steady state: leave the garage for the depot lot and come back, twice; the second round trip must add nothing.
      const mem = await page.evaluate(async () => {
        const api = window.__EPIPHANY__;
        const wait = (ms) => new Promise((r) => setTimeout(r, ms));
        const trip = async () => { api.depotLot.enter(); await wait(4000); api.depotLot.exit(); await wait(3000); return api.getWebGLMemory(); };
        const first = await trip();
        const second = await trip();
        return { first, second, delta: [second.geometries - first.geometries, second.textures - first.textures] };
      });
      console.log("[WEBGL TEARDOWN]", JSON.stringify(mem));
    }

    const totalSec = ((Date.now() - runT0) / 1000).toFixed(1);
    console.log(`[SUMMARY] consoleErrors=${consoleErrors.length} pageErrors=${pageErrors.length} failedRequests=${failedRequests.length} totalSec=${totalSec}s`);
    if (consoleErrors.length > 0 || pageErrors.length > 0 || failedRequests.length > 0) {
      throw new Error(`Runtime errors detected: console=${consoleErrors.length}, page=${pageErrors.length}, failedReq=${failedRequests.length}`);
    }
    console.log("GARAGE SHOTS CAPTURED");
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
