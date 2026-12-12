import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const stage2Src = fs.readFileSync(path.join(ROOT, "act1_stage2.js"), "utf8");
const discoverySrc = fs.readFileSync(path.join(ROOT, "act1_discovery.js"), "utf8");

test("Stage 2 keeps the laser-scanned cast-iron bench_vise visible and removes blue primitive vise boxes", () => {
  assert.doesNotMatch(stage2Src, /glbVise\.visible\s*=\s*false/, "must not hide bench_vise GLB");
  assert.match(stage2Src, /glbVise\.visible\s*=\s*true/, "keeps bench_vise GLB visible");
  assert.doesNotMatch(stage2Src, /0x3b4a58/, "no blue-gray primitive vise material");
  assert.match(stage2Src, /beveledPlate\(/, "uses beveled soft-jaw clamping inserts");
});

test("Shop rag uses thick subdivided cloth geometry clear of the dyno rig and seats the spring on top", () => {
  assert.match(stage2Src, /new THREE\.BoxGeometry\(RAG_W,\s*RAG_THICK,\s*RAG_D,\s*24,\s*2,\s*24\)/, "rag is a thick subdivided cloth mesh");
  assert.match(stage2Src, /function ragWorldPoint\(/, "parts seat using exact rag top surface height");
  assert.match(stage2Src, /inspectable\("spring"[\s\S]*0\.0144/, "spring rest clears coil radius 0.014 m above rag");
  assert.match(stage2Src, /Mat_Caliper_LCD/, "digital caliper continuity controls Mat_Caliper_LCD");
  assert.match(stage2Src, /drawSeg7\(g,\s*" 0\.00"/, "caliper reads 0.00 before measurement");
});

test("Coolant drain stream uses translucent olive-amber liquid and centered pan alignment without glaring white ripples", () => {
  assert.match(stage2Src, /Q\.panUnder\[0\]\s*=\s*Q\.cock\[0\]/, "panUnder aligns to drain cock X");
  assert.match(stage2Src, /Q\.panUnder\[2\]\s*=\s*Q\.cock\[2\]/, "panUnder aligns to drain cock Z");
  assert.match(stage2Src, /act1_drain_stream/, "custom translucent coolant stream material");
  assert.doesNotMatch(stage2Src, /0xd8efe0/, "no glaring white ripple disc material");
});

test("Key fob uses molded rounded housing with cut nickel key blade and thermometer dial avoids washout", () => {
  assert.match(discoverySrc, /fobShape\.holes\.push\(fobHole\)/, "key fob has molded eyelet hole");
  assert.match(discoverySrc, /bladeShape\.lineTo\(0\.0018/, "ignition key blade has automotive bitting cuts");
  assert.doesNotMatch(discoverySrc, /#f4f2ea/, "thermometer dial no longer uses near-white blooming albedo");
  assert.match(discoverySrc, /BIMETAL\s+STAINLESS/, "thermometer dial carries high-contrast scale markings");
  assert.doesNotMatch(stage2Src, /\u2014/, "zero em dashes in act1_stage2.js");
  assert.doesNotMatch(discoverySrc, /\u2014/, "zero em dashes in act1_discovery.js");
});

test("Beat 8 drain pan shows glossy olive-emerald coolant pool, capillary meniscus, impact ripples, and overhead catchlight", () => {
  assert.match(stage2Src, /act1_drain_pool/, "uses dedicated drain pool material");
  assert.match(stage2Src, /act1_drain_meniscus/, "renders wet capillary meniscus ring at waterline");
  assert.match(stage2Src, /act1_drain_impact_ring/, "renders persistent concentric impact ripple around falling stream");
  assert.match(stage2Src, /panCatchLight\s*=\s*new THREE\.SpotLight/, "adds subtle localized downward catchlight inside pan");
  assert.match(stage2Src, /panFluid\.receiveShadow\s*=\s*false/, "prevents undercar shadow from crushing coolant pool black");
});

test("Beat 10 hacksaw uses weathered shop tooling materials and InstancedMesh sawing shavings disposed on teardown", () => {
  assert.doesNotMatch(stage2Src, /0x8e1b17/, "removes bright neon-red toy bow material");
  assert.doesNotMatch(stage2Src, /0x2f4f86/, "removes electric-blue toy blade material");
  assert.match(stage2Src, /act1_hacksaw_frame/, "uses weathered powder-coated oxblood bow material");
  assert.match(stage2Src, /act1_hacksaw_blade/, "uses gunmetal bi-metal hacksaw blade material");
  assert.match(stage2Src, /act1_hacksaw_grip/, "uses knurled matte-black ergonomic pistol grip material");
  assert.match(stage2Src, /new THREE\.InstancedMesh\(shavingGeo,\s*shavingMat,\s*MAX_SHAVINGS\)/, "renders live sawing shavings with InstancedMesh");
  assert.match(stage2Src, /shavingMesh\.dispose\(\)/, "disposes sawing shavings InstancedMesh on teardown");
});

test("Beat 10 rusted spring and lathe-turned C26000 brass wax core inspect at true automotive scale with stainless pin", () => {
  assert.match(stage2Src, /inspectable\("spring"[\s\S]*-0\.32/, "spring inspects at realistic arm's-length distance");
  assert.match(stage2Src, /inspectable\("core"[\s\S]*-0\.30/, "brass wax core inspects at realistic arm's-length distance");
  assert.match(stage2Src, /new THREE\.LatheGeometry\(corePts,\s*36\)/, "wax core uses lathe-turned brass geometry");
  assert.match(stage2Src, /act1_core_pin_stainless/, "wax core actuator pin uses crisp brushed stainless steel material");
  assert.match(stage2Src, /rippleMat\s*=\s*K\.own\(new THREE\.MeshPhysicalMaterial\(/, "coolant ripple uses MeshPhysicalMaterial so clearcoat emits zero Three.js warnings");
  assert.match(stage2Src, /const\s+inspectGrips\s*=\s*\{[\s\S]*core:[\s\S]*spring:[\s\S]*top_half:/, "inspected valve components register bottom-edge pinch hand grips");
});

test("Under-car coolant drip uses glistening emerald teardrop on ~2.2 s period with dual ripples and clean disposal", () => {
  assert.match(discoverySrc, /period:\s*2\.2/, "under-car coolant drip falls every ~2.2 seconds");
  assert.match(discoverySrc, /act1_coolant_droplet/, "uses glistening emerald droplet material");
  assert.match(discoverySrc, /new THREE\.LatheGeometry\(dropProfile,\s*16\)/, "droplet uses pendant teardrop LatheGeometry");
  assert.match(discoverySrc, /act1_coolant_drip_source/, "renders wet meniscus bead at underside drip point");
  assert.match(discoverySrc, /act1_coolant_ripple_2/, "renders secondary concentric impact ripple ring");
  assert.match(discoverySrc, /const\s+splashGeo\s*=\s*own\(new THREE\.SphereGeometry\(/, "shares splash geometry via own() for clean disposal");
});

test("Wall phone coiled cord clears sleeve/wrist via cubic Bezier, M6 bolts pinch at hex head, and dyno condensation disposes cleanly", () => {
  const gameSrc = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const fpHandsSrc = fs.readFileSync(path.join(ROOT, "fp_hands.js"), "utf8");
  assert.match(gameSrc, /const _cordC1 = new THREE\.Vector3\(\);[\s\S]*const _cordC2 = new THREE\.Vector3\(\);/, "phone cord uses cubic Bezier clearance curve");
  assert.match(gameSrc, /const isFlangeBolt = i === 17 \|\| i === 18 \|\| i === 19;/, "M6 flange bolts anchor pinch grip on outer hex head");
  assert.match(gameSrc, /dyno_condensation_beads/, "dyno cylinder renders glistening inner-wall condensation beads");
  assert.match(gameSrc, /dyno_internal_vapor_sheen/, "dyno cylinder renders subtle warm internal vapor sheen");
  assert.match(gameSrc, /dynoCondBeadGeo\.dispose\(\);[\s\S]*dynoVaporSheenTex\.dispose\(\);/, "dyno condensation beads and vapor sheen dispose cleanly");
  assert.doesNotMatch(fpHandsSrc, /\u2014/, "zero em dashes in fp_hands.js");
});

test("garage.glb replaces duplicate pink shelf jugs with varied automotive containers and adds recessed handset acoustic hole grids", () => {
  const buf = fs.readFileSync(path.join(ROOT, "assets", "garage.glb"));
  assert.equal(buf.toString("ascii", 0, 4), "glTF");
  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.subarray(20, 20 + jsonLen).toString("utf8"));
  const matByName = new Map(gltf.materials.map((m) => [m.name, m]));
  const nodeByName = new Map(gltf.nodes.map((n) => [n.name, n]));

  // Duplicate pink retail jugs eliminated in favor of varied 1995 Detroit automotive containers
  assert.equal(matByName.has("Mat_PH_all_purpose_cleaner"), false, "duplicate pink all_purpose_cleaner jugs must be removed");
  for (const mName of [
    "Mat_Label_SolventTin",
    "Mat_Label_GearOil",
    "Mat_GearOil_Amber",
    "Mat_Label_Antifreeze",
    "Mat_Antifreeze_Dark",
  ]) {
    assert.ok(matByName.has(mName), `garage.glb must include varied automotive shelf container material ${mName}`);
  }

  // Wall phone handset carries satin bakelite + dark recessed acoustic cavity materials and multi-ring micro-hole geometry
  assert.ok(matByName.has("Mat_Phone_Handset_Bakelite"), "handset must use Mat_Phone_Handset_Bakelite material");
  assert.ok(matByName.has("Mat_Phone_Acoustic_Cavity"), "handset must use Mat_Phone_Acoustic_Cavity dark bore material");
  const handsetNode = nodeByName.get("prop_phone_handset");
  assert.ok(handsetNode && handsetNode.mesh !== undefined, "prop_phone_handset mesh node must exist");
  let handsetVerts = 0;
  for (const prim of gltf.meshes[handsetNode.mesh].primitives) {
    handsetVerts += gltf.accessors[prim.attributes.POSITION].count;
  }
  assert.ok(handsetVerts >= 3000, `prop_phone_handset (${handsetVerts} verts) must carry rich concentric acoustic perforation grids`);

  // Articulated fan & shop radio nodes stay live dynamic objects
  for (const liveName of ["prop_fan_base", "prop_fan_head", "prop_fan_blades", "prop_shop_radio"]) {
    const node = nodeByName.get(liveName);
    assert.ok(node, `garage.glb must contain living micro-motion node ${liveName}`);
    assert.equal(node.extras && node.extras.dynamic, true, `${liveName} must be marked dynamic for runtime animation`);
  }

  // Recessed cast-iron shop floor drain grate & subtle concrete oil-drip patina stay flush and collision-safe (< 0.22 m)
  const drainNode = nodeByName.get("garage_floor_drain");
  const patinaNode = nodeByName.get("garage_floor_patina");
  assert.ok(drainNode && drainNode.mesh !== undefined, "garage.glb must include recessed cast-iron garage_floor_drain");
  assert.ok(patinaNode && patinaNode.mesh !== undefined, "garage.glb must include garage_floor_patina concrete wear decal");
  assert.ok(matByName.has("Mat_Floor_Drain_Sump"), "garage.glb must include dark matte Mat_Floor_Drain_Sump material");
  assert.ok(matByName.has("Mat_Floor_Oil_Stain_Patina"), "garage.glb must include Mat_Floor_Oil_Stain_Patina material");
  const drainMaxY = Math.max(...gltf.meshes[drainNode.mesh].primitives.map((p) => gltf.accessors[p.attributes.POSITION].max[1]));
  const patinaMaxY = Math.max(...gltf.meshes[patinaNode.mesh].primitives.map((p) => gltf.accessors[p.attributes.POSITION].max[1]));
  assert.ok(drainMaxY < 0.05, `garage_floor_drain maxY (${drainMaxY.toFixed(4)} m) must sit flush on floor and below collision band`);
  assert.ok(patinaMaxY < 0.02, `garage_floor_patina maxY (${patinaMaxY.toFixed(4)} m) must sit flush on floor`);

  // Packing-tape dispenser rests flush at exact workbench elevation (y=0.900) with both front cheeks and rear heel at local y=0.000
  const tapeGunNode = nodeByName.get("tape_gun");
  assert.ok(tapeGunNode && tapeGunNode.mesh !== undefined, "garage.glb must include tape_gun node");
  const tgY = (tapeGunNode.translation || [0, 0, 0])[1];
  assert.ok(Math.abs(tgY - 0.90) <= 0.001, `tape_gun rest Y (${tgY.toFixed(4)} m) must match exact workbench top elevation 0.900 m`);
  const tgPrims = gltf.meshes[tapeGunNode.mesh].primitives;
  const redPrim = tgPrims.find((p) => gltf.materials[p.material]?.name === "Mat_ToolChest_Red");
  const rubPrim = tgPrims.find((p) => gltf.materials[p.material]?.name === "Mat_Rubber_Black");
  assert.ok(redPrim && rubPrim, "tape_gun must include Mat_ToolChest_Red side cheeks and Mat_Rubber_Black roller/heel");
  const redMinY = gltf.accessors[redPrim.attributes.POSITION].min[1];
  const rubMinY = gltf.accessors[rubPrim.attributes.POSITION].min[1];
  const rubMaxX = gltf.accessors[rubPrim.attributes.POSITION].max[0];
  assert.ok(redMinY <= 0.0005 && redMinY >= -0.001, `tape_gun red side cheek minY (${redMinY.toFixed(4)} m) must sit flush at y=0.000`);
  assert.ok(rubMinY <= 0.0005 && rubMinY >= -0.001, `tape_gun rubber roller/heel minY (${rubMinY.toFixed(4)} m) must sit flush at y=0.000`);
  assert.ok(rubMaxX >= 0.170, `tape_gun rubber heel maxX (${rubMaxX.toFixed(4)} m) must extend under the grip base`);

  // Rear-left corner props (winter wheels, jack stands, safety gas can, push broom) sit grounded in the rear-left corner
  const cornerNode = nodeByName.get("garage_rear_left_corner_props");
  assert.ok(cornerNode && cornerNode.mesh !== undefined, "garage.glb must include garage_rear_left_corner_props");
  const cornerPrims = gltf.meshes[cornerNode.mesh].primitives;
  const cornerMinY = Math.min(...cornerPrims.map((p) => gltf.accessors[p.attributes.POSITION].min[1]));
  const cornerMaxX = Math.max(...cornerPrims.map((p) => gltf.accessors[p.attributes.POSITION].max[0]));
  assert.ok(cornerMinY <= 0.002 && cornerMinY >= -0.002, `garage_rear_left_corner_props minY (${cornerMinY.toFixed(4)} m) must rest flush on floor`);
  assert.ok(cornerMaxX <= -2.35, `garage_rear_left_corner_props maxX (${cornerMaxX.toFixed(3)} m) must stay strictly in rear-left corner clear of walk path`);

  // Coiled yellow air hose carries machined brass quick-disconnect coupler fittings (Mat_Aged_Brass) on garage_extras
  const extrasNode = nodeByName.get("garage_extras");
  assert.ok(extrasNode && extrasNode.mesh !== undefined, "garage.glb must include garage_extras");
  const extrasMats = gltf.meshes[extrasNode.mesh].primitives.map((p) => gltf.materials[p.material]?.name);
  assert.ok(extrasMats.includes("Mat_Aged_Brass"), "garage_extras yellow coiled air hose must include Mat_Aged_Brass quick-disconnect coupler");
});
