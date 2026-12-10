// World-space bounding boxes of the ThermoLock-82 parts, decoded from assets/thermolock82.glb, for layout tests.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);

// Vertex positions of every part_NN node in its own frame (meters), keyed by part index.
export async function loadPartVertices(root) {
  const nodes = await decodeNodes(root, "assets/thermolock82.glb", (name) => /^part_\d{2}$/.test(name));
  const out = {};
  for (const n of nodes) out[parseInt(n.name.slice(5), 10)] = n.verts;
  return out;
}

// World-space vertices of the garage.glb meshes that sit on the workbench top (props, lamp, vise), one list per node.
export async function loadBenchPropVertices(root) {
  const skip = new Set(["workbench", "assembly_mat", "garage_contact_ao"]);
  const nodes = await decodeNodes(root, "assets/garage.glb", (name, node, isRoot) => isRoot && !skip.has(name));
  const out = {};
  for (const n of nodes) {
    const t = n.node.translation || [0, 0, 0], q = n.node.rotation || [0, 0, 0, 1], s = n.node.scale || [1, 1, 1];
    const onBench = [];
    for (const v of n.verts) {
      const w = quatRotate([v[0] * s[0], v[1] * s[1], v[2] * s[2]], q).map((c, i) => c + t[i]);
      if (w[0] > -1.2 && w[0] < 1.2 && w[2] > -2.975 && w[2] < -2.125 && w[1] > 0.902 && w[1] < 1.6) onBench.push(w);
    }
    if (onBench.length) out[n.name] = onBench;
  }
  return out;
}

function quatRotate(v, q) {
  const [x, y, z] = v, [qx, qy, qz, qw] = q;
  const ix = qw * x + qy * z - qz * y, iy = qw * y + qz * x - qx * z, iz = qw * z + qx * y - qy * x, iw = -qx * x - qy * y - qz * z;
  return [ix * qw + iw * -qx + iy * -qz - iz * -qy, iy * qw + iw * -qy + iz * -qx - ix * -qz, iz * qw + iw * -qz + ix * -qy - iy * -qx];
}

// Decoded local vertices of the mesh nodes of a Draco GLB that pass keep(name, node, isSceneRoot).
async function decodeNodes(root, file, keep) {
  const glb = fs.readFileSync(path.join(root, file));
  const jsonLen = glb.readUInt32LE(12);
  const gltf = JSON.parse(glb.subarray(20, 20 + jsonLen).toString("utf8"));
  const bin = glb.subarray(20 + jsonLen + 8);
  const draco = await require(path.join(root, "dist/vendor/draco/draco_wasm_wrapper.js"))({
    wasmBinary: fs.readFileSync(path.join(root, "dist/vendor/draco/draco_decoder.wasm"))
  });
  const decoder = new draco.Decoder();
  const roots = new Set(gltf.scenes[gltf.scene || 0].nodes);
  const out = [];
  for (const [ni, node] of gltf.nodes.entries()) {
    if (node.mesh === undefined || !keep(node.name || "", node, roots.has(ni))) continue;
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
    out.push({ name: node.name, node, verts });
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
