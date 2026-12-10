// Top-down floor plan of the garage collision map, with a check that a player (radius 0.25 m) can walk a full lap
// around the sedan. usage: node tools/proofs/floor_plan.mjs <repo> <out.png>; IGNORE="x0,z0,x1,z1" treats the obstacles
// in that box as gone (for an object that a pending garage.glb rebuild moves away).
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

const [repo, out] = process.argv.slice(2);
const data = JSON.parse(fs.readFileSync(path.join(repo, "assets/garage_collision.json"), "utf8"));
const { cols, rows, cell, x0, z0, fieldStep } = data;
const raw = Buffer.from(data.bodyField, "base64");
const dist = Float32Array.from(raw, (q) => q * fieldStep);
const R = 0.25;
// IGNORE="x0,z0,x1,z1": treat obstacles inside that box as gone (an object about to move away) and recompute distances
if (process.env.IGNORE) {
  const [ix0, iz0, ix1, iz1] = process.env.IGNORE.split(",").map(Number);
  const occ = [];
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    if (dist[r * cols + c] > cell * 0.75) continue;
    const wx = x0 + (c + 0.5) * cell, wz = z0 + (r + 0.5) * cell;
    if (wx >= ix0 && wx <= ix1 && wz >= iz0 && wz <= iz1) continue;
    occ.push([wx, wz]);
  }
  const near = (wx, wz) => wx > ix0 - 0.7 && wx < ix1 + 0.7 && wz > iz0 - 0.7 && wz < iz1 + 0.7;
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    const wx = x0 + (c + 0.5) * cell, wz = z0 + (r + 0.5) * cell;
    if (!near(wx, wz)) continue;
    let m = 0.6375;
    for (const [ox, oz] of occ) { const d = Math.hypot(wx - ox, wz - oz) - cell * 0.5; if (d < m) m = d; }
    dist[r * cols + c] = Math.max(0, m);
  }
}
const free = (c, r) => c >= 0 && r >= 0 && c < cols && r < rows && dist[r * cols + c] >= R;
const toCell = (x, z) => [Math.floor((x - x0) / cell), Math.floor((z - z0) / cell)];
const toWorld = (c, r) => [x0 + (c + 0.5) * cell, z0 + (r + 0.5) * cell];

const car = data.footprints.prop_car; // [minx, minz, maxx, maxz]
const cx = (car[0] + car[2]) / 2, cz = (car[1] + car[3]) / 2;
// Waypoints around the car, each pushed out until it is free
function waypoint(x, z, dx, dz) {
  // The freest cell on the line from the car's edge outward (up to 1.2 m)
  let best = null, bd = -1;
  for (let k = 0; k < 30; k++) {
    const [c, r] = toCell(x + dx * k * 0.04, z + dz * k * 0.04);
    if (c < 0 || r < 0 || c >= cols || r >= rows) break;
    const d = dist[r * cols + c];
    if (d > bd) { bd = d; best = [c, r]; }
  }
  if (bd < R) throw new Error("no free waypoint near " + x + "," + z + " (best clearance " + bd.toFixed(3) + ")");
  return best;
}
const wps = [
  waypoint(cx, car[1], 0, -1),   // ahead of the nose
  waypoint(car[0], cz, -1, 0),   // driver's side
  waypoint(cx, car[3], 0, 1),    // behind
  waypoint(car[2], cz, 1, 0),    // passenger side
];
function bfs(a, b) {
  const prev = new Int32Array(cols * rows).fill(-1);
  const start = a[1] * cols + a[0], goal = b[1] * cols + b[0];
  prev[start] = start;
  const q = [start];
  for (let h = 0; h < q.length; h++) {
    const i = q[h];
    if (i === goal) break;
    const c = i % cols, r = (i / cols) | 0;
    for (const [dc, dr] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nc = c + dc, nr = r + dr, j = nr * cols + nc;
      if (free(nc, nr) && prev[j] === -1) { prev[j] = i; q.push(j); }
    }
  }
  if (prev[goal] === -1) return null;
  const p = [];
  for (let i = goal; i !== start; i = prev[i]) p.push(i);
  p.push(start);
  return p.reverse();
}
const loop = [];
let ok = true;
for (let k = 0; k < 4; k++) {
  const leg = bfs(wps[k], wps[(k + 1) % 4]);
  if (!leg) { ok = false; console.log("no path from waypoint", k, "to", (k + 1) % 4); continue; }
  loop.push(...leg);
}
let wind = 0, minClear = Infinity, minAt = null;
for (let k = 0; ok && k < loop.length; k++) {
  const [ax, az] = toWorld(loop[k] % cols, (loop[k] / cols) | 0);
  const [bx, bz] = toWorld(loop[(k + 1) % loop.length] % cols, (loop[(k + 1) % loop.length] / cols) | 0);
  let d = Math.atan2(bz - cz, bx - cx) - Math.atan2(az - cz, ax - cx);
  if (d > Math.PI) d -= 2 * Math.PI;
  if (d < -Math.PI) d += 2 * Math.PI;
  wind += d;
  const dd = dist[loop[k]];
  if (dd < minClear) { minClear = dd; minAt = [ax, az]; }
}
const turns = Math.round(wind / (2 * Math.PI));
console.log(JSON.stringify({ lap: ok && Math.abs(turns) === 1, turnsAroundCar: turns, loopCells: loop.length,
  narrowestCenterClearance_m: +minClear.toFixed(3), narrowestAt: minAt && minAt.map((v) => +v.toFixed(2)),
  car_footprint: car, footprints: data.footprints }, null, 1));

// Image: 120 px per meter
const S = 120;
const W = Math.ceil(cols * cell * S), H = Math.ceil(rows * cell * S);
const img = Buffer.alloc(W * H * 3);
const onLoop = new Set(loop);
for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
  const c = Math.floor(x / (cell * S)), r = Math.floor(y / (cell * S));
  const d = dist[r * cols + c];
  let col;
  if (d <= 0.001) col = [40, 40, 44];                 // solid
  else if (d < R) col = [150, 120, 110];              // too close for the player's center
  else col = [225, 225, 218];                          // walkable
  const [wx, wz] = [x0 + x / S, z0 + y / S];
  if (wx >= car[0] && wx <= car[2] && wz >= car[1] && wz <= car[3] && (Math.abs(wx - car[0]) < 0.015 || Math.abs(wx - car[2]) < 0.015 || Math.abs(wz - car[1]) < 0.015 || Math.abs(wz - car[3]) < 0.015)) col = [200, 30, 30];
  if (onLoop.has(r * cols + c)) {
    const [mx, mz] = toWorld(c, r);
    if (Math.hypot(wx - mx, wz - mz) < 0.025) col = [30, 90, 220];
    else if (Math.abs(Math.hypot(wx - mx, wz - mz) - R) < 0.006) col = [120, 160, 235];
  }
  if (Math.abs(wx - Math.round(wx)) < 0.004 || Math.abs(wz - Math.round(wz)) < 0.004) col = col.map((v) => v * 0.8);
  img.set(col, (y * W + x) * 3);
}
// PNG
const crcTable = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
const crc = (b) => { let c = -1; for (const v of b) c = crcTable[(c ^ v) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
const rowsBuf = Buffer.alloc(H * (W * 3 + 1));
for (let y = 0; y < H; y++) img.copy(rowsBuf, y * (W * 3 + 1) + 1, y * W * 3, (y + 1) * W * 3);
const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(W, 0); ihdr.writeUInt32BE(H, 4); ihdr[8] = 8; ihdr[9] = 2;
fs.writeFileSync(out, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", zlib.deflateSync(rowsBuf)), chunk("IEND", Buffer.alloc(0))]));
console.log("wrote", out, W + "x" + H);
