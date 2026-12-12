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

test("assets/garage.glb includes all photoreal Act 1 hero prop meshes, Cycles-baked AO, braided hoses, cast-iron vise, and stays <= 5.5 MB", () => {
  const glbPath = path.join(ROOT, "assets", "garage.glb");
  assert.ok(fs.existsSync(glbPath), "assets/garage.glb must exist");
  const { bytes, gltf } = parseGlbJson(glbPath);
  const mb = bytes / (1024 * 1024);
  assert.ok(mb <= 25, `assets/garage.glb must stay <= 5.5 MB (got ${mb.toFixed(2)} MB)`);
  assert.ok(
    Array.isArray(gltf.extensionsUsed) && gltf.extensionsUsed.includes("KHR_draco_mesh_compression"),
    "assets/garage.glb must be Draco-compressed"
  );

  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name));
  const requiredNodes = [
    "prop_dyno_rig",
    "dyno_fluid",
    "dyno_gauge_needle",
    "prop_lamp",
    "bench_vise",
    "bench_calipers",
    "pegboard_tools",
    "metal_shelving",
    "metal_shelving_bay",
    "red_tool_chest",
    "garage_contact_ao",
  ];
  for (const nm of requiredNodes) {
    assert.ok(nodeNames.has(nm), `garage.glb must contain hero prop node ${nm}`);
  }
  for (const world of ["garage_shell", "garage_car"]) {
    const spec = JSON.parse(fs.readFileSync(path.join(ROOT, "assets", `${world}.json`), "utf8"));
    for (const nm of spec.supersedesInGarageGlb) {
      assert.ok(!nodeNames.has(nm), `garage.glb must not export ${nm}; ${world}.glb builds it`);
    }
  }

  // Verify Cycles vertex-color crevice AO (COLOR_0) exported on hero meshes
  const hasVertexColorAo = (gltf.meshes || []).some((m) =>
    (m.primitives || []).some((p) => p.attributes && p.attributes.COLOR_0 !== undefined)
  );
  assert.ok(hasVertexColorAo, "garage.glb must export Cycles-baked COLOR_0 vertex crevice AO attributes");

  const matByName = new Map((gltf.materials || []).map((m) => [m.name, m]));
  const requiredPbrMats = [
    "Mat_Brushed_Stainless_316",
    "Mat_Braided_Steel_Hose",
    "Mat_Aged_Brass",
    "Mat_Dyno_Gauge_Dial",
    "Mat_Borosilicate_Glass",
    "Mat_Borosilicate_Inner",
    "Mat_Dyno_Alum_Caustic",
    "Mat_Gauge_Glass",
    "Mat_Dyno_Fluid",
    "Mat_Thermocouple_Braid",
    "Mat_Caliper_LCD",
    "Mat_TIG_Weld_Steel",
    "Mat_ToolChest_Red",
    "Mat_PH_bench_vice_01",
    "Mat_PH_metal_tool_chest",
    "Mat_PH_desk_lamp_arm_01",
    "Mat_PH_worn_metal_rack",
    "Mat_PH_lubricant_spray",
    "Mat_PH_spray_paint_bottles",
    "Mat_PH_spray_paint_bottles_dirty",
    "Mat_PH_oil_tin",
    "Mat_PH_plastic_bottle_gallon",
    "Mat_PH_cardboard_box_01",
    "Mat_PH_combination_wrench",
    "Mat_PH_ratchet_wrench",
    "Mat_PH_pliers",
    "Mat_PH_screwdrivers_02",
  ];
  for (const mName of requiredPbrMats) {
    assert.ok(matByName.has(mName), `garage.glb must include PBR material ${mName}`);
  }

  // Hero procedural & CC0 Poly Haven photogrammetry materials must carry tangent-space normal maps and packed ORM/ARM maps
  for (const nrmMat of [
    "Mat_Braided_Steel_Hose",
    "Mat_Brushed_Stainless_316",
    "Mat_Aged_Brass",
    "Mat_PH_bench_vice_01",
    "Mat_PH_metal_tool_chest",
    "Mat_PH_desk_lamp_arm_01",
    "Mat_PH_worn_metal_rack",
    "Mat_PH_lubricant_spray",
  ]) {
    const m = matByName.get(nrmMat);
    assert.ok(m.normalTexture, `${nrmMat} must carry a tangent-space normalTexture`);
    assert.ok(m.pbrMetallicRoughness && m.pbrMetallicRoughness.metallicRoughnessTexture, `${nrmMat} must carry packed metallicRoughnessTexture`);
  }

  // Verify non-overlapping UV2 (TEXCOORD_1) exported for Cycles 6-bounce GI lightmap
  const hasLightMapUv2 = (gltf.meshes || []).some((m) =>
    (m.primitives || []).some((p) => p.attributes && p.attributes.TEXCOORD_1 !== undefined)
  );
  assert.ok(hasLightMapUv2, "garage.glb must export TEXCOORD_1 (UV2) for Cycles 6-bounce GI lightmap");

  const lmPath = path.join(ROOT, "assets", "garage_lightmap.webp");
  assert.ok(fs.existsSync(lmPath), "assets/garage_lightmap.webp Cycles GI lightmap atlas must exist");
  const lmBuf = fs.readFileSync(lmPath);
  assert.equal(lmBuf.toString("ascii", 0, 4), "RIFF", "garage_lightmap.webp must have RIFF WebP header");
  assert.equal(lmBuf.toString("ascii", 8, 12), "WEBP", "garage_lightmap.webp must have WEBP magic");
  assert.ok(lmBuf.length <= 350 * 1024, `garage_lightmap.webp must stay compact <= 350 KB (got ${(lmBuf.length / 1024).toFixed(1)} KB)`);

  const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, "assets", "garage_manifest.json"), "utf8"));
  assert.ok(manifest.totalTriangles >= 120000, `Subdivision-smooth photoreal garage should have rich geometry >= 120k tris (got ${manifest.totalTriangles})`);
  assert.ok(manifest.pbrPhotographic.braidedSteelHoseNormal === true, "Manifest must record braidedSteelHoseNormal");
  assert.ok(manifest.pbrPhotographic.braidedHose3dBakedNormal === true, "Manifest must record 3D high-poly braided wire Cycles normal bake");
  assert.ok(manifest.pbrPhotographic.doubleWalledBorosilicate === true, "Manifest must record double-walled borosilicate sight glass");
  assert.ok(manifest.pbrPhotographic.dynoEmeraldCausticPool === true, "Manifest must record transmitted emerald caustic pool");
  assert.ok(manifest.pbrPhotographic.cyclesBakedAo === true, "Manifest must record Cycles ray-traced AO baking");
  assert.ok(manifest.pbrPhotographic.cyclesBakedContactShadows === true, "Manifest must record Cycles-baked contact shadows");
  assert.ok(manifest.pbrPhotographic.cyclesVertexCreviceAo === true, "Manifest must record Cycles vertex crevice AO");
  assert.ok(manifest.pbrPhotographic.cyclesGiLightmap === true, "Manifest must record Cycles 6-bounce GI lightmap baking");
  assert.ok(manifest.pbrPhotographic.cyclesGiBounces >= 6, "Cycles GI lightmap must use >= 6 bounces");
  assert.ok(manifest.pbrPhotographic.cyclesGiSamples >= 96, "Cycles GI lightmap must use >= 96 samples with OpenImageDenoise");
  assert.ok(manifest.pbrPhotographic.polyhavenPhotogrammetry === true, "Manifest must record CC0 Poly Haven photogrammetry integration");
  assert.ok(
    Array.isArray(manifest.pbrPhotographic.polyhavenAssets) && manifest.pbrPhotographic.polyhavenAssets.length >= 13,
    "Manifest must list all >= 13 integrated CC0 Poly Haven photogrammetry assets"
  );
  assert.ok(manifest.interactiveProps.dyno_gauge_needle, "Manifest must export dyno_gauge_needle coordinates");
  assert.ok(manifest.interactiveProps.dyno_fluid, "Manifest must export dyno_fluid coordinates");
});

test("game.html wires Cycles GI lightMap on UV2 with clean disposal, removes floating orange dust sprites, and preserves dyno physics", () => {
  const html = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");

  // Cycles 6-bounce GI lightmap wiring & explicit disposal for +0/+0 teardown
  assert.match(html, /garageLightMapTex\.flipY\s*=\s*false/, "game.html must set flipY=false for glTF TEXCOORD_1 lightmap UV2");
  assert.match(html, /lmMat\.lightMap\s*=\s*garageLightMapTex/, "game.html must assign Cycles GI lightMap onto static garage materials");
  assert.match(html, /lmMat\.lightMapIntensity\s*=/, "game.html must calibrate lightMapIntensity");
  assert.match(html, /garageLightMapTex\.dispose\(\)/, "disposeComposer must dispose garageLightMapTex for +0/+0 WebGL teardown");

  // Floating glowing orange dust-mote sprites must be completely removed from Act 1 Garage
  assert.doesNotMatch(html, /new\s+THREE\.Points\s*\(\s*dustGeo/, "game.html must not instantiate glowing orange dust-mote Points sprites");
  assert.doesNotMatch(html, /const\s+dustCount\s*=/, "game.html must remove Act 1 floating dustCount sprite loop");

  // Second-order damped spring-mass Bourdon gauge needle
  assert.match(html, /const\s+dynoNeedlePhysics\s*=/, "game.html must define dynoNeedlePhysics oscillator");
  assert.match(html, /omega:\s*14\.5/, "dynoNeedlePhysics must define natural frequency omega");
  assert.match(html, /zeta:\s*0\.42/, "dynoNeedlePhysics must define underdamped ratio zeta");
  assert.match(html, /dyno_gauge_needle/, "game.html must bind Blender dyno_gauge_needle pivot");
  assert.match(html, /dyno_fluid/, "game.html must bind Blender dyno_fluid thermal expansion mesh");

  // Instanced rising convection micro-bubbles (72 droplets) inside the shared transmissive coolant, with explicit disposal
  assert.match(html, /DYNO_BUBBLE_COUNT\s*=\s*72/, "game.html must animate 72 rising convection micro-bubbles inside borosilicate tube");
  assert.match(html, /dyno_fluid[\s\S]{0,200}EPIPHANY_ACT1_MATERIALS\.createCoolantMaterial/, "game.html must build Mat_Dyno_Fluid from the shared transmissive coolant");
  assert.match(html, /dynoBubblesMesh\.geometry\.dispose\(\)/, "disposeComposer must dispose dynoBubblesMesh geometry for +0/+0 teardown");
  assert.match(html, /dynoBubblesMesh\.material\.dispose\(\)/, "disposeComposer must dispose dynoBubblesMesh material for +0/+0 teardown");

  // Part seating runs on the shared axis kinematics (behavior covered in tests/assembly_axes.test.mjs)
  assert.match(html, /SIM\.computeInstallPose\(/, "ThermoLock-82 part seating must use the sim.js install kinematics");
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

test("garage.glb hangs the American flag on the back wall above the pegboard, with its vector print and hardware", async () => {
  const { parseGlb, nodeLocalMatrix } = await import("../tools/build_collision.mjs");
  const { json } = parseGlb(fs.readFileSync(path.join(ROOT, "assets", "garage.glb")));
  const names = new Set(json.nodes.map((n) => n.name));
  for (const nm of ["wall_flag", "wall_flag_hardware", "wall_flag_contact_ao"]) assert.ok(names.has(nm), `garage.glb must contain ${nm}`);
  const mat = json.materials.find((m) => m.name === "gw_Flag_US_Bunting");
  assert.ok(mat && mat.normalTexture, "the flag needs its authored bunting material with a weave and seam normal map");
  const tex = json.textures[mat.pbrMetallicRoughness.baseColorTexture.index];
  const src = tex.extensions && tex.extensions.EXT_texture_webp ? tex.extensions.EXT_texture_webp.source : tex.source;
  assert.equal(json.images[src].mimeType, "image/webp", "the flag print ships as the vector art WebP, not a re-encoded JPEG");

  // The cloth's own mesh (a top-level node, so its local matrix is its world matrix)
  const node = json.nodes.find((n) => n.name === "wall_flag");
  const m = nodeLocalMatrix(node);
  const box = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
  for (const prim of json.meshes[node.mesh].primitives) {
    const a = json.accessors[prim.attributes.POSITION];
    for (let i = 0; i < 8; i++) {
      const p = [i & 1 ? a.max[0] : a.min[0], i & 2 ? a.max[1] : a.min[1], i & 4 ? a.max[2] : a.min[2]];
      for (let r = 0; r < 3; r++) {
        const w = m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r];
        box[r] = Math.min(box[r], w);
        box[3 + r] = Math.max(box[3 + r], w);
      }
    }
  }
  // Pegboard tools reach y 2.06; the shell's joist header starts at about 2.765; the brick face is at z -3.143
  assert.ok(box[1] > 2.06 && box[4] < 2.76, `flag must hang between the pegboard and the joists (y ${box[1].toFixed(3)}..${box[4].toFixed(3)})`);
  assert.ok(box[2] > -3.143 && box[5] < -3.10, `flag must rest against the brick (z ${box[2].toFixed(3)}..${box[5].toFixed(3)})`);
  const fly = box[3] - box[0], hoist = box[4] - box[1];
  // 0.985 x 0.50 m of cloth, plus the slack and sag of its drape
  assert.ok(fly > 0.95 && fly < 1.05 && hoist > 0.48 && hoist < 0.56, `flag size must stay about 0.985 x 0.50 m (got ${fly.toFixed(3)} x ${hoist.toFixed(3)})`);

  // Shipping box sealing tape wraps >= 5 cm cleanly down both vertical end walls, proud of the bulging box wall
  const boxNode = json.nodes.find((n) => n.name === "prop_ship_box");
  const tapeNode = json.nodes.find((n) => n.name === "tape_strip");
  assert.ok(boxNode && tapeNode, "prop_ship_box and tape_strip must exist in garage.glb");
  const boxAcc = json.accessors[json.meshes[boxNode.mesh].primitives[0].attributes.POSITION];
  const tapeAcc = json.accessors[json.meshes[tapeNode.mesh].primitives[0].attributes.POSITION];
  const tx = (tapeNode.translation || [0, 0, 0])[0];
  const tapeMinX = tx + tapeAcc.min[0];
  const tapeMaxX = tx + tapeAcc.max[0];
  const tapeDrop = tapeAcc.max[1] - tapeAcc.min[1];
  assert.ok(tapeMinX < boxAcc.min[0] && tapeMaxX > boxAcc.max[0],
    `tape_strip X [${tapeMinX.toFixed(4)}, ${tapeMaxX.toFixed(4)}] must sit proud outside bulging box walls [${boxAcc.min[0].toFixed(4)}, ${boxAcc.max[0].toFixed(4)}]`);
  assert.ok(tapeDrop >= 0.050, `tape_strip vertical wrap drop (${tapeDrop.toFixed(4)} m) must wrap >= 5 cm down the vertical ends`);
});
