// PR19 proof: walks straight into the prologue's walls, doors and cars with real input (the W key held, then A and D)
// and logs where the camera ends up. Each case stands the player in a plant space (plant-frame x, z, facing yaw),
// holds W, and checks the camera stayed on its side of the surface ("keep": axis, comparison, plant-frame value),
// that it stands in walk-map cells reachable from the space's spawn (never inside or behind a wall), and, for the
// parked-car gap (PR05), that A and D still move the player afterward. The office door must let the player through.
// The prologue switch is set before load; the story runtime is stubbed (each space is mounted directly).
// Usage: node tools/proofs/plant/wall_walk.mjs <baseUrl> <outDir>
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const [base, outDir] = process.argv.slice(2);
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "../../..");
fs.mkdirSync(outDir, { recursive: true });

const ORIGIN = { plant_lot: [1000, 0], plant_entrance: [1500, 0], plant_floor: [2000, 0] };
const SPAWN = { plant_lot: "plant_lot_player_stand", plant_entrance: "plant_entrance_spawn", plant_floor: "plant_floor_spawn" };
const H = Math.PI / 2;
// yaw 0 faces -z, +PI/2 faces -x, -PI/2 faces +x, PI faces +z.
const CASES = [
  { space: "plant_lot", tod: "night", name: "lot_facade_block_wall", at: [-3.0, 2.0], yaw: 0, keep: ["z", ">", 0.0] },
  { space: "plant_lot", tod: "night", name: "lot_employee_door", at: [0.0, 2.0], yaw: 0, keep: ["z", ">", 0.0] },
  { space: "plant_lot", tod: "night", name: "lot_facade_east_end", at: [20.0, 1.2], yaw: 0, keep: ["z", ">", 0.0] },
  { space: "plant_lot", tod: "night", name: "lot_building_east_corner", at: [47.4, -0.6], yaw: H, keep: ["x", ">", 46.0] },
  { space: "plant_lot", tod: "night", name: "lot_roger_car_driver_side", at: [-22.4, 22.9], yaw: -H, keep: ["x", "<", -21.795] },
  { space: "plant_lot", tod: "night", name: "lot_roger_car_nose", at: [-20.95, 19.6], yaw: Math.PI, keep: ["z", "<", 21.24] },
  { space: "plant_lot", tod: "morning", name: "lot_roger_car_tail_morning", at: [-20.95, 27.4], yaw: 0, keep: ["z", ">", 25.66] },
  { space: "plant_lot", tod: "night", name: "lot_parked_car_gap_pr05", at: [-8.67, 1.4], yaw: Math.PI, keep: ["z", "<", 2.95], strafe: true },
  { space: "plant_entrance", name: "hall_lot_door_from_inside", at: [0.0, -1.2], yaw: Math.PI, keep: ["z", "<", 0.0] },
  { space: "plant_entrance", name: "hall_west_wall", at: [0.0, -8.0], yaw: H, keep: ["reach"] },
  { space: "plant_entrance", name: "hall_east_wall", at: [0.0, -8.0], yaw: -H, keep: ["x", "<", 1.0] },
  // The locker corridor and the men's locker room (both ways in must stay open).
  { space: "plant_entrance", name: "lkr_corridor_opening_passable", at: [0.0, -11.5], yaw: -H, keep: ["x", ">", 3.0] },
  { space: "plant_entrance", name: "lkr_corridor_north_wall", at: [6.0, -11.5], yaw: 0, keep: ["z", ">", -12.4] },
  { space: "plant_entrance", name: "lkr_corridor_training_door", at: [10.0, -11.5], yaw: Math.PI, keep: ["z", "<", -10.6] },
  { space: "plant_entrance", name: "lkr_room_door_passable", at: [16.5, -11.5], yaw: -H, keep: ["x", ">", 19.6] },
  { space: "plant_entrance", name: "lkr_room_east_wall", at: [27.0, -12.2], yaw: -H, keep: ["x", "<", 29.0] },
  { space: "plant_entrance", name: "lkr_room_coverall_wall", at: [26.0, -15.0], yaw: 0, keep: ["z", ">", -16.8] },
  { space: "plant_entrance", name: "lkr_roger_bank", at: [23.4, -12.6], yaw: 0, keep: ["z", ">", -13.18] },
  { space: "plant_entrance", name: "hall_floor_doors", at: [0.0, -14.8], yaw: 0, keep: ["z", ">", -16.3] },
  { space: "plant_floor", name: "floor_doors_to_hall", at: [0.0, -17.6], yaw: Math.PI, keep: ["z", "<", -16.25] },
  { space: "plant_floor", name: "floor_south_wall", at: [10.0, -17.6], yaw: Math.PI, keep: ["z", "<", -16.0] },
  { space: "plant_floor", name: "floor_west_wall", at: [-24.8, -30.0], yaw: H, keep: ["x", ">", -26.4] },
  { space: "plant_floor", name: "floor_north_wall", at: [0.0, -58.6], yaw: 0, keep: ["z", ">", -60.8] },
  { space: "plant_floor", name: "office_west_wall", at: [20.6, -17.6], yaw: -H, keep: ["x", "<", 21.9] },
  { space: "plant_floor", name: "office_door_passable", at: [20.6, -19.71], yaw: -H, keep: ["x", ">", 22.3] }
];

function glbNode(file, name) {
  const b = fs.readFileSync(file);
  const n = b.readUInt32LE(12);
  const j = JSON.parse(b.subarray(20, 20 + n));
  const node = j.nodes.find((x) => x.name === name);
  return node && node.translation ? node.translation : [0, 0, 0];
}

// The walk map's reachable cells from the spawn, as fp_controls.js canStand floods them (radius 0.25).
const maps = {};
function walkMap(space, tod) {
  const key = space + "/" + (tod || "");
  if (maps[key]) return maps[key];
  const spec = JSON.parse(fs.readFileSync(path.join(ROOT, "assets", space + ".json")));
  const col = spec.collision;
  const rel = (col.sets && col.sets[tod || "night"]) || col.out;
  const d = JSON.parse(fs.readFileSync(path.join(ROOT, rel)));
  const body = Buffer.from(d.bodyField, "base64");
  const sp = glbNode(path.join(ROOT, spec.glb), SPAWN[space]);
  const idx = (x, z) => { const c = Math.floor((x - d.x0) / d.cell), r = Math.floor((z - d.z0) / d.cell); return c < 0 || r < 0 || c >= d.cols || r >= d.rows ? -1 : r * d.cols + c; };
  const ok = (i) => body[i] * d.fieldStep >= 0.25 - d.cell * 0.5;
  const seen = new Uint8Array(d.cols * d.rows), q = [idx(sp[0], sp[2])];
  seen[q[0]] = 1;
  while (q.length) {
    const i = q.pop(), c = i % d.cols, r = (i / d.cols) | 0;
    for (const [nc, nr] of [[c + 1, r], [c - 1, r], [c, r + 1], [c, r - 1]]) {
      if (nc < 0 || nr < 0 || nc >= d.cols || nr >= d.rows) continue;
      const k = nr * d.cols + nc;
      if (!seen[k] && ok(k)) { seen[k] = 1; q.push(k); }
    }
  }
  maps[key] = { reachable: (x, z) => { const i = idx(x, z); return i >= 0 && seen[i] === 1; }, clearance: (x, z) => { const i = idx(x, z); return i < 0 ? -1 : body[i] * d.fieldStep; } };
  return maps[key];
}

const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const results = [];
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.addInitScript(() => {
    try { localStorage.setItem("epiphany_dev_prologue", "1"); } catch (_) {}
    let real;
    const stub = { create: () => ({ update() {}, dispose() {}, view() {}, ownsView: () => false, cameraOverride: () => false, focusDistance: () => null, isAlive: () => true }) };
    Object.defineProperty(window, "EPIPHANY_PROLOGUE", { configurable: true, get: () => (real ? stub : undefined), set: (v) => { real = v; } });
  });
  await page.goto(base + "/index.html", { timeout: 240000 });
  await page.waitForFunction(() => !!(window.__EPIPHANY__ && window.__EPIPHANY__.plant && window.__EPIPHANY__.getGarageGate), null, { timeout: 300000, polling: 1000 });
  const frames = (n) => page.evaluate((n) => new Promise((r) => { let k = 0; const f = () => (++k >= n ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); }), n);
  await frames(60);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const cam = () => page.evaluate(() => { const c = window.__EPIPHANY__.getView().camera; const p = c.getWorldPosition(new c.position.constructor()); return { x: p.x, y: p.y, z: p.z }; });
  const hold = async (key, ms) => { await page.keyboard.down(key); await sleep(ms); await page.keyboard.up(key); await frames(10); };
  let mounted = "";
  for (const t of CASES) {
    const key = t.space + "/" + (t.tod || "night");
    if (mounted !== key) {
      if (mounted) await page.evaluate(() => window.__EPIPHANY__.plant.exit());
      const ok = await page.evaluate(([s, tod]) => window.__EPIPHANY__.plant.enter(s, { timeOfDay: tod }).then((h) => !!h), [t.space, t.tod || "night"]);
      if (!ok) throw new Error("could not enter " + t.space);
      await frames(30);
      mounted = key;
    }
    const placed = await page.evaluate(([x, z, yaw]) => window.__EPIPHANY__.plant.view(x, z, yaw, 0), [t.at[0], t.at[1], t.yaw]);
    // A click on the canvas takes pointer lock, as a player's first click does.
    await page.mouse.click(640, 360);
    await frames(10);
    const o = ORIGIN[t.space];
    const toPlant = (c) => ({ x: c.x - o[0], y: c.y, z: c.z - o[1] });
    const start = toPlant(await cam());
    await hold("w", 3500);
    const end = toPlant(await cam());
    const m = walkMap(t.space, t.tod);
    const r = { case: t.name, space: t.space, placed, start: [+start.x.toFixed(3), +start.z.toFixed(3)], end: [+end.x.toFixed(3), +end.z.toFixed(3)],
      moved: +Math.hypot(end.x - start.x, end.z - start.z).toFixed(3), reachable: m.reachable(end.x, end.z), clearance: +m.clearance(end.x, end.z).toFixed(3) };
    let pass = placed && r.reachable && r.clearance >= 0.15;
    if (t.keep[0] !== "reach") {
      const [ax, cmp, v] = t.keep;
      const val = end[ax];
      r.keep = `${ax} ${cmp} ${v}: ${val.toFixed(3)}`;
      pass = pass && (cmp === ">" ? val > v : val < v);
    }
    if (t.strafe) {
      const a0 = toPlant(await cam()); await hold("a", 1200); const a1 = toPlant(await cam());
      await hold("d", 2400); const d1 = toPlant(await cam());
      r.strafeA = +Math.hypot(a1.x - a0.x, a1.z - a0.z).toFixed(3);
      r.strafeD = +Math.hypot(d1.x - a1.x, d1.z - a1.z).toFixed(3);
      pass = pass && r.strafeA > 0.3 && r.strafeD > 0.3;
    }
    r.pass = !!pass;
    await page.screenshot({ path: path.join(outDir, `walk_${t.name}.png`) });
    results.push(r);
    console.log(JSON.stringify(r));
  }
  console.log("errors", JSON.stringify(errors.slice(0, 10)));
} finally {
  await browser.close();
}
fs.writeFileSync(path.join(outDir, "wall_walk.json"), JSON.stringify(results, null, 1));
const failed = results.filter((r) => !r.pass);
console.log(failed.length ? "FAILED: " + failed.map((r) => r.case).join(", ") : "all " + results.length + " cases pass");
process.exit(failed.length ? 1 : 0);
