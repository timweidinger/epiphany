import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const sim = require("../sim.js");
const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, "assets/thermolock82.json"), "utf8"));

const THREADED = [3, 4, 17, 18, 19, 20];

// Area-weighted surface centroid and covariance of every part mesh, in the part's own frame (meters).
async function measureParts() {
  const glb = fs.readFileSync(path.join(ROOT, "assets/thermolock82.glb"));
  const jsonLen = glb.readUInt32LE(12);
  const gltf = JSON.parse(glb.subarray(20, 20 + jsonLen).toString("utf8"));
  const bin = glb.subarray(20 + jsonLen + 8);
  const draco = await require(path.join(ROOT, "dist/vendor/draco/draco_wasm_wrapper.js"))({
    wasmBinary: fs.readFileSync(path.join(ROOT, "dist/vendor/draco/draco_decoder.wasm"))
  });
  const decoder = new draco.Decoder();
  const out = {};
  for (const node of gltf.nodes) {
    const match = /^part_(\d{2})$/.exec(node.name || "");
    if (!match) continue;
    let area = 0;
    const c = [0, 0, 0];
    const s = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
    for (const prim of gltf.meshes[node.mesh].primitives) {
      const ext = prim.extensions.KHR_draco_mesh_compression;
      const view = gltf.bufferViews[ext.bufferView];
      const data = bin.subarray(view.byteOffset || 0, (view.byteOffset || 0) + view.byteLength);
      const mesh = new draco.Mesh();
      const status = decoder.DecodeArrayToMesh(new Int8Array(data.buffer, data.byteOffset, data.byteLength), data.byteLength, mesh);
      assert.ok(status.ok(), `${node.name} must decode`);
      const positions = new draco.DracoFloat32Array();
      decoder.GetAttributeFloatForAllPoints(mesh, decoder.GetAttributeByUniqueId(mesh, ext.attributes.POSITION), positions);
      const face = new draco.DracoInt32Array();
      for (let f = 0; f < mesh.num_faces(); f++) {
        decoder.GetFaceFromMesh(mesh, f, face);
        const p = [0, 1, 2].map((k) => [0, 1, 2].map((i) => positions.GetValue(face.GetValue(k) * 3 + i)));
        const e1 = p[1].map((v, i) => v - p[0][i]);
        const e2 = p[2].map((v, i) => v - p[0][i]);
        const a = 0.5 * Math.hypot(e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]);
        const g = [0, 1, 2].map((i) => (p[0][i] + p[1][i] + p[2][i]) / 3);
        area += a;
        for (let i = 0; i < 3; i++) {
          c[i] += a * g[i];
          for (let j = 0; j < 3; j++) s[i][j] += a * g[i] * g[j];
        }
      }
      draco.destroy(positions);
      draco.destroy(face);
      draco.destroy(mesh);
    }
    const centroid = c.map((v) => v / area);
    out[parseInt(match[1], 10)] = {
      centroid,
      cov: s.map((row, i) => row.map((v, j) => v / area - centroid[i] * centroid[j]))
    };
  }
  return out;
}

test("every rotational ThermoLock-82 part spins about its own symmetry axis, through its pivot", async () => {
  const measured = await measureParts();
  assert.equal(Object.keys(measured).length, 20, "thermolock82.glb must hold all 20 parts");
  for (let idx = 2; idx <= 20; idx++) {
    const key = "part_" + String(idx).padStart(2, "0");
    const axis = sim.ASSEMBLY_KINEMATICS[idx].axis;
    // The game applies the axis in assembly space, which equals the part's own frame only with no installed rotation.
    assert.deepEqual(manifest.parts[key].installedRot, [0, 0, 0], `${key} must be authored in its installed orientation`);
    const a = axis.findIndex((v) => Math.abs(v) === 1);
    assert.ok(a >= 0, `${key} spin axis must be a principal axis`);
    const [p, q] = [0, 1, 2].filter((i) => i !== a);
    const { centroid, cov } = measured[idx];
    // The helical spring and the open circlip are only nearly symmetric; machined and threaded parts are exact.
    const strict = THREADED.includes(idx);
    const offAxisMm = Math.hypot(centroid[p], centroid[q]) * 1000;
    assert.ok(offAxisMm < (strict ? 0.05 : 1.0), `${key} pivot must sit on its spin axis (off by ${offAxisMm.toFixed(3)} mm)`);
    const anisotropy = Math.abs(cov[p][p] - cov[q][q]) / Math.max(cov[p][p], cov[q][q]);
    assert.ok(anisotropy < (strict ? 0.005 : 0.03), `${key} must be round about its spin axis (anisotropy ${anisotropy.toFixed(4)})`);
    const tilt = Math.max(Math.abs(cov[a][p]), Math.abs(cov[a][q])) / Math.sqrt(cov[a][a] * Math.max(cov[p][p], cov[q][q]));
    assert.ok(tilt < (strict ? 0.01 : 0.1), `${key} spin axis must not be tilted off the symmetry axis (tilt ${tilt.toFixed(4)})`);
  }
});

test("each part's insertion axis points out of the hole it seats in", () => {
  // Bore stack along +X; inlet fitting on -X; bypass fitting on +Z; sensor plug on +Y (assets/thermolock82.json ports).
  for (let idx = 2; idx <= 20; idx++) {
    const expected = idx === 3 ? [-1, 0, 0] : idx === 4 ? [0, 0, 1] : idx === 20 ? [0, 1, 0] : [1, 0, 0];
    assert.deepEqual(sim.ASSEMBLY_KINEMATICS[idx].axis, expected, `part ${idx} axis`);
    const exp = manifest.parts["part_" + String(idx).padStart(2, "0")].explodedOffset;
    const dot = exp[0] * expected[0] + exp[1] * expected[1] + exp[2] * expected[2];
    assert.ok(dot / Math.hypot(...exp) > 0.95, `part ${idx} must also explode outward along its insertion axis`);
  }
});

test("install motion aligns, then slides along the axis, then turns a right-hand thread at its pitch", () => {
  for (let idx = 1; idx <= 20; idx++) {
    const kin = sim.ASSEMBLY_KINEMATICS[idx];
    const fullSpin = (kin.threadTurns || 0) * 2 * Math.PI;
    const duration = sim.computeInstallPose(kin, 0, "full").duration;
    let prev = sim.computeInstallPose(kin, 0, "full");
    assert.equal(prev.carry, 0, `part ${idx} starts on the tray`);
    for (let step = 1; step <= 400; step++) {
      const pose = sim.computeInstallPose(kin, (duration * step) / 400, "full");
      assert.ok(pose.carry >= prev.carry && pose.along <= prev.along + 1e-12 && pose.spin <= prev.spin + 1e-12, `part ${idx} never backs up`);
      if (pose.carry < 1) assert.equal(pose.along, prev.along, `part ${idx} does not enter the hole before it is on the axis`);
      if (pose.spin < fullSpin) {
        // Spin only falls: clockwise seen from the head. Advance per turn equals the pitch.
        assert.ok(Math.abs(pose.along - (pose.spin / (2 * Math.PI)) * kin.threadPitch) < 1e-12, `part ${idx} advances one pitch per turn`);
      }
      prev = pose;
    }
    assert.deepEqual([prev.carry, prev.along, prev.spin, prev.done], [1, 0, 0, true], `part ${idx} ends exactly on its seat`);
  }
});

test("torque bolts stop snug for the wrench, which then turns them the final torque angle onto the seat", () => {
  for (const idx of [17, 18, 19]) {
    const kin = sim.ASSEMBLY_KINEMATICS[idx];
    assert.equal(sim.BOM_PARTS[idx - 1].needsTorque, true);
    const snug = sim.computeInstallPose(kin, 60, "snug");
    assert.ok(snug.done && Math.abs(snug.spin - kin.torqueAngle) < 1e-12, `bolt ${idx} waits one torque angle short`);
    const start = sim.computeInstallPose(kin, 0, "torque");
    assert.ok(Math.abs(start.spin - snug.spin) < 1e-12 && Math.abs(start.along - snug.along) < 1e-12, `bolt ${idx} torque pull starts from the snug pose`);
    const end = sim.computeInstallPose(kin, start.duration, "torque");
    assert.deepEqual([end.along, end.spin, end.done], [0, 0, true], `bolt ${idx} ends on its seat`);
  }
});
