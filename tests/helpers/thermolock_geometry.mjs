// World-space bounding boxes of the ThermoLock-82 parts, decoded from assets/thermolock82.glb, for layout tests.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);

// Vertex positions of every part_NN node in its own frame (meters), keyed by part index.
export async function loadPartVertices(root) {
  const glb = fs.readFileSync(path.join(root, "assets/thermolock82.glb"));
  const jsonLen = glb.readUInt32LE(12);
  const gltf = JSON.parse(glb.subarray(20, 20 + jsonLen).toString("utf8"));
  const bin = glb.subarray(20 + jsonLen + 8);
  const draco = await require(path.join(root, "dist/vendor/draco/draco_wasm_wrapper.js"))({
    wasmBinary: fs.readFileSync(path.join(root, "dist/vendor/draco/draco_decoder.wasm"))
  });
  const decoder = new draco.Decoder();
  const out = {};
  for (const node of gltf.nodes) {
    const match = /^part_(\d{2})$/.exec(node.name || "");
    if (!match) continue;
    const verts = [];
    for (const prim of gltf.meshes[node.mesh].primitives) {
      const ext = prim.extensions.KHR_draco_mesh_compression;
      const view = gltf.bufferViews[ext.bufferView];
      const data = bin.subarray(view.byteOffset || 0, (view.byteOffset || 0) + view.byteLength);
      const mesh = new draco.Mesh();
      const status = decoder.DecodeArrayToMesh(new Int8Array(data.buffer, data.byteOffset, data.byteLength), data.byteLength, mesh);
      if (!status.ok()) throw new Error(`${node.name} does not decode`);
      const positions = new draco.DracoFloat32Array();
      decoder.GetAttributeFloatForAllPoints(mesh, decoder.GetAttributeByUniqueId(mesh, ext.attributes.POSITION), positions);
      for (let i = 0; i < mesh.num_points(); i++) {
        verts.push([positions.GetValue(i * 3), positions.GetValue(i * 3 + 1), positions.GetValue(i * 3 + 2)]);
      }
      draco.destroy(positions);
      draco.destroy(mesh);
    }
    out[parseInt(match[1], 10)] = verts;
  }
  draco.destroy(decoder);
  return out;
}

// Three.js Euler order XYZ: v' = Rx(Ry(Rz(v))).
function rotate(v, rot) {
  const [ax, ay, az] = rot || [0, 0, 0];
  let [x, y, z] = v;
  let c = Math.cos(az), s = Math.sin(az);
  [x, y] = [c * x - s * y, s * x + c * y];
  c = Math.cos(ay); s = Math.sin(ay);
  [x, z] = [c * x + s * z, -s * x + c * z];
  c = Math.cos(ax); s = Math.sin(ax);
  [y, z] = [c * y - s * z, s * y + c * z];
  return [x, y, z];
}

// Axis-aligned world box { min, max } of a part placed at pos with Euler rotation rot.
export function worldBox(verts, pos, rot) {
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (const v of verts) {
    const w = rotate(v, rot);
    for (let i = 0; i < 3; i++) {
      const p = w[i] + pos[i];
      if (p < min[i]) min[i] = p;
      if (p > max[i]) max[i] = p;
    }
  }
  return { min, max };
}

// Depth (m) by which two boxes overlap on their least-overlapping axis; zero or negative means apart.
export function overlapDepth(a, b) {
  let depth = Infinity;
  for (let i = 0; i < 3; i++) depth = Math.min(depth, Math.min(a.max[i], b.max[i]) - Math.max(a.min[i], b.min[i]));
  return depth;
}
