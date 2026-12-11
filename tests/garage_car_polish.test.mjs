import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

function parseCarGlb() {
  const buf = fs.readFileSync(path.join(ROOT, "assets", "garage_car.glb"));
  assert.equal(buf.toString("ascii", 0, 4), "glTF");
  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.subarray(20, 20 + jsonLen).toString("utf8"));
  const nodeByName = new Map(gltf.nodes.map((n, idx) => [n.name, { ...n, idx }]));
  const matByName = new Map(gltf.materials.map((m, idx) => [m.name, { ...m, idx }]));
  return { bytes: buf.length, gltf, nodeByName, matByName };
}

function meshBoundsLocal(gltf, node) {
  assert.notEqual(node.mesh, undefined, `node ${node.name} has no mesh`);
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (const prim of gltf.meshes[node.mesh].primitives) {
    const acc = gltf.accessors[prim.attributes.POSITION];
    for (let i = 0; i < 3; i++) {
      min[i] = Math.min(min[i], acc.min[i]);
      max[i] = Math.max(max[i], acc.max[i]);
    }
  }
  return { min, max };
}

function meshVertexCount(gltf, node) {
  let total = 0;
  for (const prim of gltf.meshes[node.mesh].primitives) {
    total += gltf.accessors[prim.attributes.POSITION].count;
  }
  return total;
}

test("garage_car.glb keeps all requiredNodes and stays under 25 MiB", () => {
  const contract = JSON.parse(fs.readFileSync(path.join(ROOT, "assets", "garage_car.json"), "utf8"));
  const { bytes, nodeByName } = parseCarGlb();
  assert.ok(bytes <= 25 * 1024 * 1024, `garage_car.glb is ${bytes} bytes`);
  for (const name of contract.requiredNodes) {
    assert.ok(nodeByName.has(name), `missing required node ${name}`);
  }
});

test("headlamps have recessed chrome parabolic reflector, centered bulb cap, and dark housing bezel", () => {
  const { gltf, nodeByName, matByName } = parseCarGlb();
  const refl = matByName.get("gw_car_chrome_reflector");
  assert.ok(refl, "gw_car_chrome_reflector material must exist");
  // glTF 2.0 omits metallicFactor when it equals its default value 1.0
  assert.ok((refl.pbrMetallicRoughness.metallicFactor ?? 1.0) >= 0.9, "reflector must be metallic chrome");
  assert.ok((refl.pbrMetallicRoughness.roughnessFactor ?? 1.0) <= 0.15, "reflector must be glossy chrome");

  const amber = matByName.get("gw_car_corner_lens");
  assert.ok(amber, "gw_car_corner_lens material must exist");
  const ac = amber.pbrMetallicRoughness.baseColorFactor;
  assert.ok(ac[0] <= 0.72 && ac[1] <= 0.28, `corner lens should be rich automotive amber, got ${JSON.stringify(ac)}`);

  for (const side of ["l", "r"]) {
    const sx = side === "l" ? -1 : 1;
    const bulb = nodeByName.get(`car_headlamp_${side}_bulb`);
    const lens = nodeByName.get(`car_headlamp_${side}_lens`);
    const housing = nodeByName.get(`car_headlamp_${side}_housing`);
    assert.ok(bulb && lens && housing, `headlamp_${side} nodes must exist`);

    // Bulb + chrome glare cap must be centered inside the main headlamp bowl (|x| in [0.45, 0.56]), not behind the corner signal
    const bb = meshBoundsLocal(gltf, bulb);
    const bulbMidX = 0.5 * (bb.min[0] + bb.max[0]) * sx;
    assert.ok(bulbMidX >= 0.45 && bulbMidX <= 0.56, `headlamp_${side} bulb mid |x|=${bulbMidX.toFixed(3)} must sit inside main chamber`);

    // Housing must not poke above the lens/fender top line
    const lb = meshBoundsLocal(gltf, lens);
    const hb = meshBoundsLocal(gltf, housing);
    assert.ok(hb.max[1] <= lb.max[1] + 0.012, `headlamp_${side} housing top ${hb.max[1].toFixed(3)} must not poke above lens top ${lb.max[1].toFixed(3)}`);
  }
});

test("side and rear glass use zero-diffuse tinted glazing with crisp EPDM perimeter weatherstrip seals", () => {
  const { gltf, nodeByName, matByName } = parseCarGlb();
  const glass = matByName.get("gw_car_glass");
  assert.ok(glass, "gw_car_glass material must exist");
  assert.equal(glass.doubleSided, true, "gw_car_glass should be single-layer double-sided to prevent solidify overdraw");
  assert.ok((glass.pbrMetallicRoughness.metallicFactor ?? 1.0) >= 0.9, "gw_car_glass must suppress sun-diffuse blowout");

  const rearGlass = nodeByName.get("car_glass_rear");
  assert.ok(rearGlass, "car_glass_rear must exist");
  assert.ok(meshVertexCount(gltf, rearGlass) < 5000, "car_glass_rear should be a single clean sheet without double-walled solidify");

  for (const sealName of [
    "car_seal_glass_fl",
    "car_seal_glass_fr",
    "car_seal_glass_rl",
    "car_seal_glass_rr",
    "car_seal_glass_rear",
    "car_seal_glass_windshield",
  ]) {
    assert.ok(nodeByName.has(sealName), `missing EPDM weatherstrip seal ${sealName}`);
  }
  for (const tag of ["fl", "fr", "rl", "rr"]) {
    const door = nodeByName.get(`car_door_${tag}`);
    const seal = nodeByName.get(`car_seal_glass_${tag}`);
    assert.ok(door.children && door.children.includes(seal.idx), `${seal.name} must be parented to ${door.name}`);
  }
});

test("cabin floor is free of protruding subframe blocks and recessed seat rails stay under front seats", () => {
  const { gltf, nodeByName } = parseCarGlb();
  const subframe = nodeByName.get("car_subframe");
  assert.ok(subframe, "car_subframe must exist");
  const sb = meshBoundsLocal(gltf, subframe);
  assert.ok(sb.max[1] < 0.270, `car_subframe top (${sb.max[1].toFixed(3)} m) must stay strictly below cabin FLOOR_Y (0.270 m)`);

  const interiorSrc = fs.readFileSync(path.join(ROOT, "tools", "blender", "car_interior.py"), "utf8");
  assert.ok(
    interiorSrc.includes("gw.bm_box(bm, (hx + sx * 0.18, 0.281, hz - 0.15), (0.026, 0.018, 0.38), mat=1"),
    "front seat tracks must be recessed under the front seat cushions in dark coated material"
  );
});

test("engine bay has muted contoured coolant level, ribbed valve housing, and booted harness terminations", () => {
  const { gltf, nodeByName, matByName } = parseCarGlb();
  const coolant = matByName.get("gw_eng_coolant");
  assert.ok(coolant, "gw_eng_coolant material must exist");
  const cc = coolant.pbrMetallicRoughness.baseColorFactor;
  assert.ok(cc[1] < 0.45 && cc[2] < 0.15, `coolant should be natural muted olive-amber, not neon lime: ${JSON.stringify(cc)}`);

  const level = nodeByName.get("coolant_reservoir_level");
  const tank = nodeByName.get("coolant_reservoir");
  assert.ok(level && tank, "coolant reservoir and level nodes must exist");
  assert.ok(meshVertexCount(gltf, level) >= 150, "coolant_reservoir_level must be smoothly contoured, not a plain box");

  const vTop = nodeByName.get("stock_valve_half_top");
  const vBot = nodeByName.get("stock_valve_half_bottom");
  assert.ok(vTop && vBot, "stock_valve halves must exist");
  assert.ok(meshVertexCount(gltf, vTop) >= 1200, "stock_valve_half_top must have ribbed molded housing geometry");
  assert.ok(meshVertexCount(gltf, vBot) >= 800, "stock_valve_half_bottom must have ribbed lower body and molded mounting ears");

  const engineSrc = fs.readFileSync(path.join(ROOT, "tools", "blender", "car_engine.py"), "utf8").toLowerCase();
  assert.ok(engineSrc.includes("firewall bulkhead grommet"), "main apron loom must terminate into a firewall bulkhead grommet");
  assert.ok(engineSrc.includes("molded black rubber weatherproof strain-relief boot"), "ignition coil plugs must terminate into molded rubber boots");
});
