// Frame pacing and camera yaw-step smoothness while turning the view, per space: lot, hallway, locker room,
// press floor and garage bench. In each spot the view turns a full circle at 90 degrees a second twice (the first
// turn sees everything for the first time, the second is warm) while rAF intervals, rendered camera yaw steps,
// long tasks, targeting stats and a CPU profile (GC and top self time) are recorded.
// Usage: PLAYWRIGHT_PATH=... [SPOTS=lot,hallway,locker,press,bench | SPOTS=bench] node tools/proofs/turn_pacing.mjs URL [out.json]
import { createRequire } from "node:module";
import fs from "node:fs";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH || "playwright");
const [url, outJson] = process.argv.slice(2);
if (!url) { console.error("Usage: node tools/proofs/turn_pacing.mjs URL [out.json]"); process.exit(2); }

const SPOTS = {
  lot: { space: "plant_lot", node: "plant_lot_player_stand" },
  hallway: { space: "plant_entrance", node: "plant_entrance_spawn" },
  locker: { space: "plant_entrance", node: "plant_entrance_locker", back: 0.9 },
  press: { space: "plant_floor", node: "plant_floor_station" },
  bench: { space: "garage" }
};
const want = (process.env.SPOTS || "lot,hallway,locker,press,bench").split(",").map((s) => s.trim()).filter(Boolean);
for (const name of want) {
  if (!SPOTS[name]) { console.error("Unknown spot:", name); process.exit(2); }
}

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium",
  headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"]
});

const pct = (a, p) => a.length ? a[Math.min(a.length - 1, Math.floor(p / 100 * a.length))] : null;
const wrapRad = (a) => { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };

const errs = [];
const result = {};
const spaceMeta = {};

async function openPage(prologueOn) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
  const page = await ctx.newPage();
  page.on("console", (m) => { if (m.type() === "error") errs.push(m.text().slice(0, 200)); });
  page.on("pageerror", (e) => { errs.push("pageerror: " + e.message.slice(0, 200)); });
  await page.addInitScript((on) => {
    localStorage.clear();
    localStorage.setItem("epiphany_dev_prologue", on ? "1" : "0");
    window.__long = [];
    try {
      new PerformanceObserver((l) => {
        for (const e of l.getEntries()) window.__long.push([e.startTime, e.duration]);
      }).observe({ type: "longtask", buffered: true });
    } catch (_) {}
  }, prologueOn);
  await page.goto(url, { timeout: 120000 });
  // Headless Chromium stops sending animation frames to an idle page, so waits force frames with screenshots.
  const until = async (fn, ms, arg) => {
    const end = Date.now() + ms;
    while (Date.now() < end) {
      await page.screenshot({ timeout: 120000 });
      if (await page.evaluate(fn, arg)) return true;
    }
    return false;
  };
  await until(() => !!(window.__EPIPHANY__ && window.__EPIPHANY__.getGarageGate), 120000);
  const cdp = await ctx.newCDPSession(page);
  await cdp.send("Profiler.enable");
  await cdp.send("Profiler.setSamplingInterval", { interval: 1000 });
  return { ctx, page, cdp, until };
}

async function measureSpot(page, cdp, until, name) {
  await until(() => false, 2000);
  result[name] = {};
  for (const pass of ["first", "warm"]) {
    await cdp.send("Profiler.start");
    const r = await page.evaluate(() => new Promise((done, fail) => {
      try {
        const E = window.__EPIPHANY__, FP = E.fp, G = E.getScene(), cam = E.getView().camera, tmp = new G.THREE.Vector3();
        const camYaw = () => { cam.getWorldDirection(tmp); return Math.atan2(-tmp.x, -tmp.z); };
        const p0 = FP.getPose(), yaw0 = p0.yaw, pitch0 = p0.pitch, t = [], yaws = [], t0 = performance.now(), longFrom = window.__long.length;
        let maxSlowCasts = 0, maxSlowTris = 0;
        let started = false;
        function step(now) {
          try {
            if (started) {
              t.push(now);
              yaws.push(camYaw());
              if (FP.aimStats) {
                if (FP.aimStats.slowCasts > maxSlowCasts) maxSlowCasts = FP.aimStats.slowCasts;
                if (FP.aimStats.slowTriangles > maxSlowTris) maxSlowTris = Math.round(FP.aimStats.slowTriangles);
              }
            }
            started = true;
            const k = Math.max(0, (now - t0) / 4000);
            FP.setLook(yaw0 + k * Math.PI * 2, pitch0);
            if (k < 1) requestAnimationFrame(step);
            else {
              const aim = FP.aimStats ? Object.assign({}, FP.aimStats, { maxSlowCasts, maxSlowTris }) : null;
              done({ t, yaws, aim, long: window.__long.slice(longFrom).map((x) => [Math.round(x[0] - t0), Math.round(x[1])]) });
            }
          } catch (err) { fail(err); }
        }
        step(t0);
      } catch (err) { fail(err); }
    }));
    const { profile } = await cdp.send("Profiler.stop");
    const d = [];
    for (let i = 1; i < r.t.length; i++) d.push(r.t[i] - r.t[i - 1]);
    const sorted = d.slice().sort((a, b) => a - b);

    // Per-frame rendered camera yaw steps (radians -> degrees). Skip the very first delta if startup lagged.
    const dyDeg = [];
    for (let i = 1; i < r.yaws.length; i++) {
      const stepRad = Math.abs(wrapRad(r.yaws[i] - r.yaws[i - 1]));
      dyDeg.push(stepRad * 180 / Math.PI);
    }
    const ySlice = dyDeg.length > 4 ? dyDeg.slice(1) : dyDeg;
    const yMean = ySlice.length ? ySlice.reduce((a, b) => a + b, 0) / ySlice.length : 0;
    const yVar = ySlice.length ? ySlice.reduce((a, b) => a + (b - yMean) ** 2, 0) / ySlice.length : 0;
    const ySd = Math.sqrt(yVar);
    const yMax = ySlice.length ? Math.max(...ySlice) : 0;

    const byId = new Map(profile.nodes.map((n) => [n.id, n]));
    const self = new Map();
    profile.samples.forEach((id, i) => {
      const f = byId.get(id).callFrame;
      const key = (f.functionName || "(anon)") + " " + (f.url || "").replace(/.*\//, "") + ":" + (f.lineNumber + 1);
      self.set(key, (self.get(key) || 0) + (profile.timeDeltas[i + 1] || 0) / 1000);
    });
    const top = [...self.entries()]
      .filter(([k]) => !/^\((idle|program|root)\)/.test(k))
      .sort((a, b) => b[1] - a[1])
      .slice(0, 8)
      .map(([k, v]) => Math.round(v) + " ms " + k);

    result[name][pass] = {
      frames: d.length,
      p50: +pct(sorted, 50).toFixed(1),
      p95: +pct(sorted, 95).toFixed(1),
      p99: +pct(sorted, 99).toFixed(1),
      max: +sorted[sorted.length - 1].toFixed(1),
      over50: d.filter((x) => x > 50).length,
      yawMeanDeg: +yMean.toFixed(3),
      yawSpread: yMean > 0 ? +(ySd / yMean).toFixed(3) : 0,
      yawVarDeg2: +yVar.toFixed(4),
      yawMaxOverMean: yMean > 0 ? +(yMax / yMean).toFixed(2) : 0,
      aim: r.aim,
      longTasks: r.long.sort((a, b) => b[1] - a[1]).slice(0, 5),
      gcMs: Math.round([...self.entries()].filter(([k]) => /garbage collector/.test(k)).reduce((a, [, v]) => a + v, 0)),
      top
    };
    console.log(name, pass, JSON.stringify(result[name][pass]));
  }
}

const plantSpots = want.filter((n) => SPOTS[n].space !== "garage");
const garageSpots = want.filter((n) => SPOTS[n].space === "garage");

if (plantSpots.length) {
  const { ctx, page, cdp, until } = await openPage(true);
  const plantReady = () => { const p = window.__EPIPHANY__.getPrologueLoading(); return !!(p && p.plantGate && p.plantGate.ready); };
  let current = null;
  for (const name of plantSpots) {
    const s = SPOTS[name];
    if (current !== s.space) {
      await page.evaluate((sp) => { window.__EPIPHANY__.plant.enter(sp); }, s.space);
      const ok = await until(plantReady, 400000);
      if (!ok) { result[name] = { error: "plantGate timeout for " + s.space }; continue; }
      current = s.space;
      const meta = await page.evaluate((sp) => {
        const p = window.__EPIPHANY__.getPrologueLoading();
        return {
          gate: p && p.plantGate ? p.plantGate.timings : null,
          occludersMs: p && p.plantOccluderMs ? p.plantOccluderMs[sp] : null,
          aim: window.__EPIPHANY__.fp && window.__EPIPHANY__.fp.aimStats ? Object.assign({}, window.__EPIPHANY__.fp.aimStats) : null
        };
      }, s.space);
      spaceMeta[s.space] = meta;
      console.log("space", s.space, JSON.stringify(meta));
    }
    const placed = await page.evaluate(({ node, back }) => {
      const E = window.__EPIPHANY__, P = E.plant, n = P.space && P.space.nodes && P.space.nodes[node];
      if (!n) return "no node " + node;
      const v = n.getWorldPosition(new (E.getScene().THREE.Vector3)());
      if (E.fp.isFocused && E.fp.isFocused()) E.fp.exitFocus();
      E.fp.setPose({ x: v.x, z: v.z + (back || 0), yaw: 0, pitch: 0 });
      return "ok";
    }, s);
    if (placed !== "ok") { result[name] = { error: placed }; continue; }
    await measureSpot(page, cdp, until, name);
  }
  await ctx.close();
}

if (garageSpots.length) {
  const { ctx, page, cdp, until } = await openPage(false);
  const glbOk = await until(() => {
    const E = window.__EPIPHANY__;
    if (!E || !E.getGlbStatus) return false;
    const g = E.getGlbStatus();
    return !!(g.garage && g.thermolock);
  }, 400000);
  if (!glbOk) throw new Error("garage GLB load timeout");
  await page.evaluate(() => window.__EPIPHANY__.startNew());
  const gateOk = await until(() => window.__EPIPHANY__.getGarageGate().ready, 400000);
  if (!gateOk) throw new Error("garageGate ready timeout");
  const placed = await page.evaluate(() => {
    const E = window.__EPIPHANY__, G = E.getScene(), c = new G.THREE.Vector3();
    E.setCameraMode("fp");
    const mat = G.scene.getObjectByName("assembly_mat") || G.scene.getObjectByName("workbench");
    if (!mat) return "no assembly_mat or workbench";
    const box = new G.THREE.Box3().setFromObject(mat);
    if (box.isEmpty()) mat.getWorldPosition(c);
    else box.getCenter(c);
    E.fp.setPose({ x: c.x, z: c.z + 0.72, yaw: 0, pitch: -0.3 });
    return "ok";
  });
  const gMeta = await page.evaluate(() => ({
    gate: window.__EPIPHANY__.getGarageGate().timings,
    aim: window.__EPIPHANY__.fp && window.__EPIPHANY__.fp.aimStats ? Object.assign({}, window.__EPIPHANY__.fp.aimStats) : null
  }));
  spaceMeta.garage = gMeta;
  console.log("space garage", JSON.stringify(gMeta));
  if (placed !== "ok") {
    for (const name of garageSpots) result[name] = { error: placed };
  } else {
    for (const name of garageSpots) await measureSpot(page, cdp, until, name);
  }
  await ctx.close();
}

if (outJson) fs.writeFileSync(outJson, JSON.stringify({ result, spaceMeta, errors: errs }, null, 1));
console.log("errors", JSON.stringify(errs));
await browser.close();
