import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

function parseGlbJson(glbPath) {
  const buf = fs.readFileSync(glbPath);
  assert.equal(buf.toString("ascii", 0, 4), "glTF", "GLB must start with glTF magic");
  const jsonLen = buf.readUInt32LE(12);
  return {
    bytes: buf.length,
    gltf: JSON.parse(buf.slice(20, 20 + jsonLen).toString("utf8")),
  };
}

test("assets/garage.glb includes all photoreal Act 1 hero prop meshes, braided hoses, cast-iron vise, and stays <= 7.0 MB", () => {
  const glbPath = path.join(ROOT, "assets", "garage.glb");
  assert.ok(fs.existsSync(glbPath), "assets/garage.glb must exist");
  const { bytes, gltf } = parseGlbJson(glbPath);
  const mb = bytes / (1024 * 1024);
  assert.ok(mb <= 7.0, `assets/garage.glb must stay <= 7.0 MB (got ${mb.toFixed(2)} MB)`);
  assert.ok(
    Array.isArray(gltf.extensionsUsed) && gltf.extensionsUsed.includes("KHR_draco_mesh_compression"),
    "assets/garage.glb must be Draco-compressed"
  );

  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name));
  const requiredNodes = [
    "prop_dyno_rig",
    "dyno_fluid",
    "dyno_gauge_needle",
    "bench_vise",
    "bench_calipers",
    "pegboard_tools",
    "prop_car",
    "metal_shelving",
    "metal_shelving_bay",
    "red_tool_chest",
  ];
  for (const nm of requiredNodes) {
    assert.ok(nodeNames.has(nm), `garage.glb must contain hero prop node ${nm}`);
  }

  const matByName = new Map((gltf.materials || []).map((m) => [m.name, m]));
  const requiredPbrMats = [
    "Mat_Cast_Iron_Vise",
    "Mat_Brushed_Stainless_316",
    "Mat_Braided_Steel_Hose",
    "Mat_Aged_Brass",
    "Mat_Dyno_Gauge_Dial",
    "Mat_Borosilicate_Glass",
    "Mat_Dyno_Fluid",
    "Mat_Thermocouple_Braid",
    "Mat_Caliper_LCD",
    "Mat_Cast_Alum_Engine",
    "Mat_Slotted_Steel",
    "Mat_ToolChest_Red",
    "Mat_Car_Charcoal_Paint",
    "Mat_Headlight_Multi",
  ];
  for (const mName of requiredPbrMats) {
    assert.ok(matByName.has(mName), `garage.glb must include PBR material ${mName}`);
  }

  // Braided steel hose & cast-iron vise must carry Sobel normal maps and packed ORM maps
  for (const nrmMat of ["Mat_Braided_Steel_Hose", "Mat_Cast_Iron_Vise", "Mat_Brushed_Stainless_316", "Mat_Aged_Brass", "Mat_Slotted_Steel"]) {
    const m = matByName.get(nrmMat);
    assert.ok(m.normalTexture, `${nrmMat} must carry a tangent-space normalTexture`);
    assert.ok(m.pbrMetallicRoughness && m.pbrMetallicRoughness.metallicRoughnessTexture, `${nrmMat} must carry packed metallicRoughnessTexture`);
  }

  const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, "assets", "garage_manifest.json"), "utf8"));
  assert.ok(manifest.totalTriangles >= 55000, `Upgraded photoreal garage should have rich geometry >= 55k tris (got ${manifest.totalTriangles})`);
  assert.ok(manifest.pbrPhotographic.braidedSteelHoseNormal === true, "Manifest must record braidedSteelHoseNormal");
  assert.ok(manifest.interactiveProps.dyno_gauge_needle, "Manifest must export dyno_gauge_needle coordinates");
  assert.ok(manifest.interactiveProps.dyno_fluid, "Manifest must export dyno_fluid coordinates");
});

test("game.html implements second-order damped spring-mass Bourdon needle, convection bubbles, and threaded part seating", () => {
  const html = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");

  // Second-order damped spring-mass Bourdon gauge needle
  assert.match(html, /const\s+dynoNeedlePhysics\s*=/, "game.html must define dynoNeedlePhysics oscillator");
  assert.match(html, /omega:\s*14\.5/, "dynoNeedlePhysics must define natural frequency omega");
  assert.match(html, /zeta:\s*0\.42/, "dynoNeedlePhysics must define underdamped ratio zeta");
  assert.match(html, /dyno_gauge_needle/, "game.html must bind Blender dyno_gauge_needle pivot");
  assert.match(html, /dyno_fluid/, "game.html must bind Blender dyno_fluid thermal expansion mesh");

  // Instanced rising convection micro-bubbles with explicit disposal
  assert.match(html, /DYNO_BUBBLE_COUNT\s*=\s*36/, "game.html must animate rising convection micro-bubbles inside borosilicate tube");
  assert.match(html, /dynoBubblesMesh\.geometry\.dispose\(\)/, "disposeComposer must dispose dynoBubblesMesh geometry for +0/+0 teardown");
  assert.match(html, /dynoBubblesMesh\.material\.dispose\(\)/, "disposeComposer must dispose dynoBubblesMesh material for +0/+0 teardown");

  // Weighted spring-damped part seating with thread rotation
  assert.match(html, /isThreaded/, "ThermoLock-82 part seating must differentiate threaded fittings/bolts");
  assert.match(html, /springRemain/, "ThermoLock-82 part seating must use damped mechanical spring settle");
  assert.match(html, /getDynoPhysics\s*:/, "window.__EPIPHANY__ must expose getDynoPhysics telemetry");
});

test("assets/thermolock82.glb uses photographic CNC steel PBR plate and preserves exact 20-part manifest", () => {
  const glbPath = path.join(ROOT, "assets", "thermolock82.glb");
  const jsonPath = path.join(ROOT, "assets", "thermolock82.json");
  assert.ok(fs.existsSync(glbPath), "assets/thermolock82.glb must exist");
  assert.ok(fs.existsSync(jsonPath), "assets/thermolock82.json must exist");
  const { bytes } = parseGlbJson(glbPath);
  assert.ok(bytes / (1024 * 1024) <= 2.5, "thermolock82.glb must stay compact <= 2.5 MB");
  const spec = JSON.parse(fs.readFileSync(jsonPath, "utf8"));
  assert.equal(Object.keys(spec.parts || {}).length, 20, "thermolock82.json must keep all 20 parts");
});
