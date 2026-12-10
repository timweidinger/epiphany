// Builds assets/garage_collision.json (or, given a space contract such as assets/plant_lot.json, that space's map): the 2D floor plan the first-person controller collides with, stored as
// a distance field. It is derived from the triangles of assets/garage.glb and of every world GLB beside it (an
// assets/*.json with "glb" and "supersedesInGarageGlb", such as garage_shell.json), minus the garage.glb nodes each
// world GLB replaces, so it follows the models. Rerun after every rebuild of any of them:
//   bash build.sh && node tools/build_collision.mjs
// (build.sh fetches the three.js package whose Draco decoder this script uses.)
// tests/fp_controls.test.mjs fails when the stored sources or their sha256 no longer match the GLBs.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const DRACO_JS = path.join(REPO, ".cache/three-r187/pkg/node_modules/three/examples/jsm/libs/draco/gltf/draco_decoder.js");

// Geometry between these heights blocks a standing or crouching adult. Lower things (cords, stains,
// cardboard, the door threshold) can be stepped over; higher things (rafters, lights) clear the head.
export const BAND_MIN_Y = 0.22;
export const BAND_MAX_Y = 1.9;
// Geometry above this height also stops the head when the player leans forward (bench tops and fenders do not).
export const HEAD_MIN_Y = 1.25;
export const CELL = 0.08;
// Each cell stores the distance from its center to the nearest blocking surface, in steps of FIELD_STEP, in one byte.
export const FIELD_STEP = 0.0025;
const MAX_DIST = 255 * FIELD_STEP;
// Flat decals that sit on the floor or walls and never block.
const SKIP_NODES = new Set(["garage_floor", "floor_oil_stains", "garage_contact_ao"]);
// Objects the game aims the player at or tests against: their footprints are stored by name.
// garage.glb nodes the room layout moves (garage_world.js LAYOUT), by name: their column-major move matrix
const GARAGE_WORLD = createRequire(import.meta.url)("../garage_world.js");
const LAYOUT_MOVES = new Map();
GARAGE_WORLD.LAYOUT.forEach(function (move) {
  const m = GARAGE_WORLD.moveMatrix(move);
  move.nodes.forEach(function (n) { LAYOUT_MOVES.set(n, m); });
});
const NAMED_FOOTPRINTS = ["workbench", "prop_car", "prop_house_door", "garage_door", "metal_shelving", "metal_shelving_bay", "red_tool_chest", "prop_phone", "prop_dyno_rig", "prop_ship_box"];

export function parseGlb(buf) {
  if (buf.readUInt32LE(0) !== 0x46546c67) throw new Error("not a GLB file");
  let off = 12, json = null, bin = null;
  while (off < buf.length) {
    const len = buf.readUInt32LE(off), type = buf.readUInt32LE(off + 4);
    const chunk = buf.subarray(off + 8, off + 8 + len);
    if (type === 0x4e4f534a) json = JSON.parse(chunk.toString("utf8"));
    else if (type === 0x004e4942) bin = chunk;
    off += 8 + len;
  }
  return { json, bin };
}

export function mat4Mul(a, b) {
  const o = new Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
    o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
  }
  return o;
}

export function nodeLocalMatrix(n) {
  if (n.matrix) return n.matrix;
  const t = n.translation || [0, 0, 0], q = n.rotation || [0, 0, 0, 1], s = n.scale || [1, 1, 1];
  const [x, y, z, w] = q;
  return [
    (1 - 2 * (y * y + z * z)) * s[0], 2 * (x * y + z * w) * s[0], 2 * (x * z - y * w) * s[0], 0,
    2 * (x * y - z * w) * s[1], (1 - 2 * (x * x + z * z)) * s[1], 2 * (y * z + x * w) * s[1], 0,
    2 * (x * z + y * w) * s[2], 2 * (y * z - x * w) * s[2], (1 - 2 * (x * x + y * y)) * s[2], 0,
    t[0], t[1], t[2], 1,
  ];
}

// Calls visit(objectName, worldMatrix, primitive) for every mesh primitive in the default scene. objectName is the
// name of the primitive's ancestor at nameDepth (0: the top-level node; 1: its child, for GLBs wrapped in one root).
// With nameDepth 0 (garage.glb), the nodes the room layout moves come back at their moved place.
export function forEachPrimitive(json, visit, nameDepth) {
  const IDENT = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  const walk = function (idx, parent, depth, objName) {
    const n = json.nodes[idx];
    const world = mat4Mul(parent, nodeLocalMatrix(n));
    const name = depth <= (nameDepth || 0) ? n.name || "" : objName;
    const placed = !nameDepth && LAYOUT_MOVES.has(name) ? mat4Mul(LAYOUT_MOVES.get(name), world) : world;
    if (n.mesh !== undefined) json.meshes[n.mesh].primitives.forEach(function (p) { visit(name, placed, p); });
    (n.children || []).forEach(function (c) { walk(c, world, depth + 1, name); });
  };
  json.scenes[json.scene || 0].nodes.forEach(function (i) { walk(i, IDENT, 0, ""); });
}

// The GLBs the collision map is built from: garage.glb, then each world GLB that replaces some of its nodes.
// Each source is { path (relative to the repo), file, nameDepth, skip: Set of object names left out }.
export function collisionSources(repo) {
  const assets = path.join(repo, "assets");
  const garageSkip = new Set(SKIP_NODES);
  const worlds = [];
  fs.readdirSync(assets).filter(function (f) { return f.endsWith(".json"); }).sort().forEach(function (f) {
    let spec;
    try { spec = JSON.parse(fs.readFileSync(path.join(assets, f), "utf8")); } catch (e) { return; }
    if (!spec || typeof spec.glb !== "string" || !Array.isArray(spec.supersedesInGarageGlb)) return;
    if (!fs.existsSync(path.join(repo, spec.glb))) return;
    spec.supersedesInGarageGlb.forEach(function (n) { garageSkip.add(n); });
    worlds.push({ path: spec.glb, file: path.join(repo, spec.glb), nameDepth: 1, skip: new Set(SKIP_NODES) });
  });
  return [{ path: "assets/garage.glb", file: path.join(assets, "garage.glb"), nameDepth: 0, skip: garageSkip }].concat(worlds);
}

export async function loadDraco() {
  if (!fs.existsSync(DRACO_JS)) throw new Error("Draco decoder not found at " + DRACO_JS + ". Run bash build.sh first.");
  const factory = new Function("require", "__dirname", fs.readFileSync(DRACO_JS, "utf8") + ";return DracoDecoderModule;")(createRequire(import.meta.url), path.dirname(DRACO_JS));
  return await factory({});
}

export function decodePrimitive(draco, json, bin, prim) {
  const ext = prim.extensions && prim.extensions.KHR_draco_mesh_compression;
  if (!ext) {
    const read = function (accIdx) {
      const acc = json.accessors[accIdx], bv = json.bufferViews[acc.bufferView];
      const comps = { SCALAR: 1, VEC3: 3 }[acc.type];
      const Ctor = { 5126: Float32Array, 5123: Uint16Array, 5125: Uint32Array, 5121: Uint8Array }[acc.componentType];
      const start = (bv.byteOffset || 0) + (acc.byteOffset || 0);
      const stride = bv.byteStride || comps * Ctor.BYTES_PER_ELEMENT;
      const out = new Ctor(acc.count * comps);
      const dv = new DataView(bin.buffer, bin.byteOffset + start);
      for (let i = 0; i < acc.count; i++) for (let c = 0; c < comps; c++) {
        const o = i * stride + c * Ctor.BYTES_PER_ELEMENT;
        out[i * comps + c] = Ctor === Float32Array ? dv.getFloat32(o, true) : Ctor === Uint32Array ? dv.getUint32(o, true) : Ctor === Uint16Array ? dv.getUint16(o, true) : dv.getUint8(o);
      }
      return out;
    };
    const pos = read(prim.attributes.POSITION);
    const idx = prim.indices !== undefined ? read(prim.indices) : Uint32Array.from({ length: pos.length / 3 }, function (_, i) { return i; });
    return { pos, idx };
  }
  const bv = json.bufferViews[ext.bufferView];
  const data = bin.subarray(bv.byteOffset || 0, (bv.byteOffset || 0) + bv.byteLength);
  const decoder = new draco.Decoder();
  const mesh = new draco.Mesh();
  const status = decoder.DecodeArrayToMesh(data, data.length, mesh);
  if (!status.ok()) throw new Error("Draco decode failed: " + status.error_msg());
  const attr = decoder.GetAttributeByUniqueId(mesh, ext.attributes.POSITION);
  const nv = mesh.num_points(), nf = mesh.num_faces();
  const pPtr = draco._malloc(nv * 12);
  decoder.GetAttributeDataArrayForAllPoints(mesh, attr, draco.DT_FLOAT32, nv * 12, pPtr);
  const pos = new Float32Array(draco.HEAPF32.buffer, pPtr, nv * 3).slice();
  draco._free(pPtr);
  const iPtr = draco._malloc(nf * 12);
  decoder.GetTrianglesUInt32Array(mesh, nf * 12, iPtr);
  const idx = new Uint32Array(draco.HEAPF32.buffer, iPtr, nf * 3).slice();
  draco._free(iPtr);
  draco.destroy(mesh);
  draco.destroy(decoder);
  return { pos, idx };
}

// Clips a convex polygon (flat [x, y, z, ...]) to keep the side where sign * (y - plane) >= 0.
function clipY(poly, plane, sign) {
  const out = [];
  const n = poly.length / 3;
  for (let i = 0; i < n; i++) {
    const a = i * 3, b = ((i + 1) % n) * 3;
    const da = sign * (poly[a + 1] - plane), db = sign * (poly[b + 1] - plane);
    if (da >= 0) out.push(poly[a], poly[a + 1], poly[a + 2]);
    if ((da >= 0) !== (db >= 0)) {
      const t = da / (da - db);
      out.push(poly[a] + (poly[b] - poly[a]) * t, plane, poly[a + 2] + (poly[b + 2] - poly[a + 2]) * t);
    }
  }
  return out;
}

// Lowers each grid cell's distance to the XZ projection of a convex polygon (0 inside it). Cells farther
// than MAX_DIST keep their value.
function stampPoly(grid, poly) {
  const n = poly.length / 3;
  let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity, area = 0;
  for (let i = 0; i < n; i++) {
    const ax = poly[i * 3], az = poly[i * 3 + 2], bx = poly[((i + 1) % n) * 3], bz = poly[((i + 1) % n) * 3 + 2];
    minX = Math.min(minX, ax); maxX = Math.max(maxX, ax);
    minZ = Math.min(minZ, az); maxZ = Math.max(maxZ, az);
    area += ax * bz - bx * az;
  }
  const c0 = Math.max(0, Math.floor((minX - MAX_DIST - grid.x0) / grid.cell)), c1 = Math.min(grid.cols - 1, Math.ceil((maxX + MAX_DIST - grid.x0) / grid.cell));
  const r0 = Math.max(0, Math.floor((minZ - MAX_DIST - grid.z0) / grid.cell)), r1 = Math.min(grid.rows - 1, Math.ceil((maxZ + MAX_DIST - grid.z0) / grid.cell));
  const solid = Math.abs(area) > 1e-9, sign = area > 0 ? 1 : -1;
  for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) {
    const i = r * grid.cols + c;
    if (grid.dist[i] === 0) continue;
    const px = grid.x0 + (c + 0.5) * grid.cell, pz = grid.z0 + (r + 0.5) * grid.cell;
    let best = Infinity, inside = solid;
    for (let k = 0; k < n; k++) {
      const ax = poly[k * 3], az = poly[k * 3 + 2], ex = poly[((k + 1) % n) * 3] - ax, ez = poly[((k + 1) % n) * 3 + 2] - az;
      const wx = px - ax, wz = pz - az;
      if ((ex * wz - ez * wx) * sign < 0) inside = false;
      const len2 = ex * ex + ez * ez, t = len2 > 0 ? Math.min(1, Math.max(0, (wx * ex + wz * ez) / len2)) : 0;
      best = Math.min(best, (wx - ex * t) * (wx - ex * t) + (wz - ez * t) * (wz - ez * t));
    }
    const d = inside ? 0 : Math.sqrt(best);
    if (d < grid.dist[i]) grid.dist[i] = d;
  }
}

function packField(dist) {
  const q = new Uint8Array(dist.length);
  for (let i = 0; i < dist.length; i++) q[i] = Math.min(255, Math.floor(dist[i] / FIELD_STEP));
  return Buffer.from(q).toString("base64");
}

export async function buildCollision(repo) {
  const draco = await loadDraco();
  const manifest = JSON.parse(fs.readFileSync(path.join(repo, "assets/garage_manifest.json"), "utf8"));
  const bx = manifest.bounds.x, bz = manifest.bounds.z;
  const pad = 0.24;
  const x0 = bx[0] - pad, z0 = bz[0] - pad;
  const cols = Math.ceil((bx[1] + pad - x0) / CELL), rows = Math.ceil((bz[1] + pad - z0) / CELL);
  const body = { cell: CELL, x0, z0, cols, rows, dist: new Float32Array(cols * rows).fill(MAX_DIST) };
  const head = { cell: CELL, x0, z0, cols, rows, dist: new Float32Array(cols * rows).fill(MAX_DIST) };
  const footprints = {};
  const sources = collisionSources(repo).map(function (src) {
    const buf = fs.readFileSync(src.file);
    const { json, bin } = parseGlb(buf);
    forEachPrimitive(json, function (name, m, prim) {
      if (src.skip.has(name)) return;
      const { pos, idx } = decodePrimitive(draco, json, bin, prim);
      const w = new Float32Array(pos.length);
      for (let i = 0; i < pos.length; i += 3) {
        const x = pos[i], y = pos[i + 1], z = pos[i + 2];
        w[i] = m[0] * x + m[4] * y + m[8] * z + m[12];
        w[i + 1] = m[1] * x + m[5] * y + m[9] * z + m[13];
        w[i + 2] = m[2] * x + m[6] * y + m[10] * z + m[14];
      }
      const fp = NAMED_FOOTPRINTS.indexOf(name) !== -1 ? (footprints[name] || (footprints[name] = [Infinity, Infinity, -Infinity, -Infinity])) : null;
      for (let t = 0; t < idx.length; t += 3) {
        const tri = [];
        for (let k = 0; k < 3; k++) { const v = idx[t + k] * 3; tri.push(w[v], w[v + 1], w[v + 2]); }
        let poly = clipY(tri, BAND_MIN_Y, 1);
        if (poly.length >= 9) poly = clipY(poly, BAND_MAX_Y, -1);
        if (poly.length < 9) continue;
        stampPoly(body, poly);
        if (fp) for (let k = 0; k < poly.length; k += 3) {
          fp[0] = Math.min(fp[0], poly[k]); fp[1] = Math.min(fp[1], poly[k + 2]);
          fp[2] = Math.max(fp[2], poly[k]); fp[3] = Math.max(fp[3], poly[k + 2]);
        }
        const hp = clipY(poly, HEAD_MIN_Y, 1);
        if (hp.length >= 9) stampPoly(head, hp);
      }
    }, src.nameDepth);
    return { path: src.path, sha256: crypto.createHash("sha256").update(buf).digest("hex") };
  });
  Object.keys(footprints).forEach(function (k) { footprints[k] = footprints[k].map(function (v) { return Math.round(v * 1000) / 1000; }); });
  return {
    sources,
    bandY: [BAND_MIN_Y, BAND_MAX_Y],
    headBandY: [HEAD_MIN_Y, BAND_MAX_Y],
    cell: CELL,
    x0: Math.round(x0 * 1000) / 1000,
    z0: Math.round(z0 * 1000) / 1000,
    cols,
    rows,
    room: { x: bx, z: bz },
    footprints,
    fieldStep: FIELD_STEP,
    bodyField: packField(body.dist),
    headField: packField(head.dist),
  };
}

// Collision map for a space outside the garage (the prologue plant), from its contract JSON (for example
// assets/plant_lot.json): "glb", and "collision" with "out", "bounds" {x, z}, "cell", "skipNodes" (flat or
// never-blocking objects), "boxes" (extra solids such as parked cars: center, half, yawDeg) and "footprints"
// (object names whose XZ extent is stored). Same format as garage_collision.json, so createNav reads it as is.
// A space whose solids change with the story (cars that arrive later) lists "sets" { name: outPath }; a box with
// "sets": [names] is stamped only into those maps, and buildSpaceCollision(repo, specRel, setName) builds one.
export async function buildSpaceCollision(repo, specRel, setName) {
  const spec = JSON.parse(fs.readFileSync(path.join(repo, specRel), "utf8"));
  const col = spec.collision;
  const cell = col.cell || CELL;
  const draco = await loadDraco();
  const x0 = col.bounds.x[0], z0 = col.bounds.z[0];
  const cols = Math.ceil((col.bounds.x[1] - x0) / cell), rows = Math.ceil((col.bounds.z[1] - z0) / cell);
  const body = { cell, x0, z0, cols, rows, dist: new Float32Array(cols * rows).fill(MAX_DIST) };
  const head = { cell, x0, z0, cols, rows, dist: new Float32Array(cols * rows).fill(MAX_DIST) };
  const skip = new Set(col.skipNodes || []);
  const named = new Set(col.footprints || []);
  const footprints = {};
  const buf = fs.readFileSync(path.join(repo, spec.glb));
  const { json, bin } = parseGlb(buf);
  forEachPrimitive(json, function (name, m, prim) {
    if (skip.has(name)) return;
    const { pos, idx } = decodePrimitive(draco, json, bin, prim);
    const fp = named.has(name) ? (footprints[name] || (footprints[name] = [Infinity, Infinity, -Infinity, -Infinity])) : null;
    for (let t = 0; t < idx.length; t += 3) {
      const tri = [];
      for (let k = 0; k < 3; k++) {
        const v = idx[t + k] * 3, x = pos[v], y = pos[v + 1], z = pos[v + 2];
        tri.push(m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], m[2] * x + m[6] * y + m[10] * z + m[14]);
      }
      let poly = clipY(tri, BAND_MIN_Y, 1);
      if (poly.length >= 9) poly = clipY(poly, BAND_MAX_Y, -1);
      if (poly.length < 9) continue;
      stampPoly(body, poly);
      if (fp) for (let k = 0; k < poly.length; k += 3) {
        fp[0] = Math.min(fp[0], poly[k]); fp[1] = Math.min(fp[1], poly[k + 2]);
        fp[2] = Math.max(fp[2], poly[k]); fp[3] = Math.max(fp[3], poly[k + 2]);
      }
      const hp = clipY(poly, HEAD_MIN_Y, 1);
      if (hp.length >= 9) stampPoly(head, hp);
    }
  }, 1);
  // Boxes: their XZ rectangle, yawed about +y. Dynamic boxes (doors) are left to the runtime.
  (col.boxes || []).forEach(function (b) {
    if (b.dynamic) return;
    if (setName && b.sets && b.sets.indexOf(setName) === -1) return;
    const a = (b.yawDeg || 0) * Math.PI / 180, c = Math.cos(a), s = Math.sin(a);
    const quad = [];
    [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(function (q) {
      const lx = q[0] * b.half[0], lz = q[1] * b.half[2];
      quad.push(b.center[0] + c * lx + s * lz, 0.5, b.center[2] - s * lx + c * lz);
    });
    stampPoly(body, quad);
    if (b.center[1] + b.half[1] > HEAD_MIN_Y) stampPoly(head, quad);
  });
  Object.keys(footprints).forEach(function (k) { footprints[k] = footprints[k].map(function (v) { return Math.round(v * 1000) / 1000; }); });
  return {
    sources: [{ path: spec.glb, sha256: crypto.createHash("sha256").update(buf).digest("hex") }],
    spec: specRel,
    bandY: [BAND_MIN_Y, BAND_MAX_Y],
    headBandY: [HEAD_MIN_Y, BAND_MAX_Y],
    cell,
    x0: Math.round(x0 * 1000) / 1000,
    z0: Math.round(z0 * 1000) / 1000,
    cols,
    rows,
    room: { x: col.bounds.x, z: col.bounds.z },
    footprints,
    fieldStep: FIELD_STEP,
    bodyField: packField(body.dist),
    headField: packField(head.dist),
  };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const specRel = process.argv[2];
  if (specRel) {
    const spec = JSON.parse(fs.readFileSync(path.join(REPO, specRel), "utf8"));
    const outs = spec.collision.sets ? Object.entries(spec.collision.sets) : [[null, spec.collision.out]];
    for (const [setName, out] of outs) {
      const data = await buildSpaceCollision(REPO, specRel, setName);
      fs.writeFileSync(path.join(REPO, out), JSON.stringify(data) + "\n");
      console.log("wrote " + out + " (" + data.cols + " x " + data.rows + " cells of " + data.cell + " m)");
    }
  } else {
    const out = path.join(REPO, "assets/garage_collision.json");
    const data = await buildCollision(REPO);
    fs.writeFileSync(out, JSON.stringify(data) + "\n");
    console.log("wrote " + out + " (" + data.cols + " x " + data.rows + " cells of " + data.cell + " m)");
  }
}
