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
  assert.equal(amber.alphaMode, "BLEND", "gw_car_corner_lens must use alpha BLEND for translucent Fresnel prism depth");
  assert.ok(amber.normalTexture, "gw_car_corner_lens must carry fluted SAE Fresnel prism normalTexture");
  const ac = amber.pbrMetallicRoughness.baseColorFactor;
  if (ac) {
    assert.ok(ac[0] <= 0.72 && ac[1] <= 0.28, `corner lens should be rich automotive amber, got ${JSON.stringify(ac)}`);
  } else {
    assert.ok(amber.pbrMetallicRoughness.baseColorTexture, "gw_car_corner_lens must carry fluted translucent amber prism baseColorTexture");
  }

  const headLens = matByName.get("gw_car_headlamp_lens");
  assert.ok(headLens, "gw_car_headlamp_lens material must exist");
  const hlc = headLens.pbrMetallicRoughness.baseColorFactor || [1, 1, 1, 1];
  assert.ok(hlc[0] <= 0.25 && hlc[1] <= 0.28 && hlc[3] <= 0.16,
    `gw_car_headlamp_lens must use crystal-clear low-haze glass so parabolic chrome reflectors read cleanly, got ${JSON.stringify(hlc)}`);
  assert.ok((headLens.pbrMetallicRoughness.roughnessFactor ?? 1.0) <= 0.06,
    "gw_car_headlamp_lens roughness must stay optically clear <= 0.06");
  assert.ok((refl.pbrMetallicRoughness.roughnessFactor ?? 1.0) <= 0.05,
    "gw_car_chrome_reflector must stay mirror-chrome <= 0.05");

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

test("headlamp lenses avoid high-frequency moire, antenna clears open hood, glass suppresses glare with copper defroster, and cockpit/bay details exist", () => {
  const { gltf, nodeByName, matByName } = parseCarGlb();

  // 1. Headlamp lenses use clean blended glazing and housings sit behind lenses on both sides
  const lensMat = matByName.get("gw_car_headlamp_lens");
  assert.ok(lensMat, "gw_car_headlamp_lens must exist");
  assert.equal(lensMat.alphaMode, "BLEND", "gw_car_headlamp_lens must use alpha BLEND to prevent screen-space refraction moire");
  for (const side of ["l", "r"]) {
    const lens = nodeByName.get(`car_headlamp_${side}_lens`);
    const housing = nodeByName.get(`car_headlamp_${side}_housing`);
    const lb = meshBoundsLocal(gltf, lens);
    const hb = meshBoundsLocal(gltf, housing);
    assert.ok(hb.min[2] >= lb.min[2] + 0.004, `headlamp_${side} housing front z=${hb.min[2].toFixed(4)} must stay strictly behind lens front z=${lb.min[2].toFixed(4)}`);
  }

  // 2. Whip radio antenna sits cleanly on the rear quarter panel outside the open hood sweep
  const ant = nodeByName.get("car_antenna");
  assert.ok(ant, "car_antenna must exist");
  const ab = meshBoundsLocal(gltf, ant);
  assert.ok(ab.min[2] > 1.2, `car_antenna z=${ab.min[2].toFixed(3)} must sit on rear quarter panel, well clear of open hood`);

  // 3. Car glass uses calm non-blowout specular roughness and rear window has copper defroster traces
  const glass = matByName.get("gw_car_glass");
  assert.ok((glass.pbrMetallicRoughness.roughnessFactor ?? 0) >= 0.14, "gw_car_glass roughness must suppress nuclear-white sun glare");
  assert.ok(!glass.extensions?.KHR_materials_clearcoat || (glass.extensions.KHR_materials_clearcoat.clearcoatFactor ?? 0) <= 0.1,
    "gw_car_glass must not add a full-strength clearcoat glare spike");
  const defroster = nodeByName.get("car_rear_defroster");
  assert.ok(defroster, "car_rear_defroster must exist");
  assert.ok(matByName.has("gw_car_defroster_copper"), "gw_car_defroster_copper material must exist");

  // 4. Driver side mirror uses realistic cool silver-mirror metalness/roughness and upgraded steering/column detail
  const mirrorMat = matByName.get("gw_car_mirror_glass");
  assert.ok(mirrorMat, "gw_car_mirror_glass must exist");
  assert.ok((mirrorMat.pbrMetallicRoughness.metallicFactor ?? 0) >= 0.9, "mirror glass must be metallic");
  assert.ok((mirrorMat.pbrMetallicRoughness.roughnessFactor ?? 1) <= 0.10, "mirror glass must be glossy");
  const wheel = nodeByName.get("steering_wheel");
  assert.ok(wheel && meshVertexCount(gltf, wheel) >= 2500, "steering_wheel must include sculpted horn pad, emblem, and horn press pads");

  // 5. Battery hold-down J-bolt strap, braided negative cable, and lower radiator drain support exist
  assert.ok(matByName.has("gw_eng_braided_cable"), "gw_eng_braided_cable material must exist for braided negative cable");
  const engineSrc = fs.readFileSync(path.join(ROOT, "tools", "blender", "car_engine.py"), "utf8").toLowerCase();
  assert.ok(engineSrc.includes("drain-port framing bracket"), "lower radiator core support must frame the drain petcock");
  assert.ok(engineSrc.includes("battery hold-down j-bolt"), "battery must include J-bolt hold-down strap");

  // 6. Open hood underside has stamped X-braced inner frame, charcoal insulation pad, push clips, steel striker loop, and prop rod
  for (const hoodPart of ["car_hood_inner", "car_hood_insulation", "car_hood_clips", "car_hood_latch", "car_hood_grommet", "hood_prop_rod"]) {
    assert.ok(nodeByName.has(hoodPart), `missing open-hood underside node ${hoodPart}`);
  }
  assert.ok(matByName.has("gw_car_latch_steel"), "gw_car_latch_steel material must exist for steel hood striker loop");
  const mc = mirrorMat.pbrMetallicRoughness.baseColorFactor;
  assert.ok(mc[2] >= mc[1] && mc[1] >= mc[0], `mirror glass baseColor should carry cool silver-blue tint, got ${JSON.stringify(mc)}`);
  assert.equal(mirrorMat.pbrMetallicRoughness.baseColorTexture, undefined, "mirror glass must NOT use a hardcoded painted road/sky baseColorTexture");
  assert.equal(mirrorMat.emissiveTexture, undefined, "mirror glass must NOT bake fake emissive reflection stickers");
  assert.ok((mirrorMat.pbrMetallicRoughness.metallicFactor ?? 0) >= 0.95, "mirror glass must use silvered mirror metalness >= 0.95");
  assert.ok((mirrorMat.pbrMetallicRoughness.roughnessFactor ?? 1) <= 0.05, "mirror glass must use optically smooth roughness <= 0.05");

  // Sleek beveled 1990s aerodynamic mirror housings (no chunky block) and engine-bay coolant weep residue
  for (const side of ["l", "r"]) {
    const mh = nodeByName.get(`car_mirror_${side}`);
    assert.ok(mh, `car_mirror_${side} must exist`);
    const mb = meshBoundsLocal(gltf, mh);
    const height = mb.max[1] - mb.min[1];
    assert.ok(height <= 0.115, `car_mirror_${side} height ${height.toFixed(3)} m must stay sleek`);
  }
  assert.ok(nodeByName.has("engine_coolant_weep_crust"), "engine_coolant_weep_crust must exist around thermostat housing neck");
  assert.ok(matByName.has("gw_eng_coolant_weep_crust"), "gw_eng_coolant_weep_crust material must exist");

  // 7. Hood insulation carries matted charcoal fiberglass PBR maps, tail lamps use fluted BLEND lenses, and tires touch y=0
  const feltMat = matByName.get("gw_car_hood_insulation");
  assert.ok(feltMat && feltMat.pbrMetallicRoughness.baseColorTexture && feltMat.normalTexture && feltMat.pbrMetallicRoughness.metallicRoughnessTexture,
    "gw_car_hood_insulation must carry color, normal, and ORM maps for matted charcoal fiberglass grain");
  for (const tailName of ["gw_car_taillamp_lens", "gw_car_tail_amber_lens"]) {
    const tm = matByName.get(tailName);
    assert.ok(tm, `${tailName} must exist`);
    assert.equal(tm.alphaMode, "BLEND", `${tailName} must use alpha BLEND so recessed parabolic reflectors read cleanly`);
    assert.ok(tm.normalTexture, `${tailName} must carry fluted prism normalTexture`);
  }
  for (const tag of ["fl", "fr", "rl", "rr"]) {
    const wheelNode = nodeByName.get(`car_wheel_${tag}`);
    const tireNode = nodeByName.get(`car_tire_${tag}`);
    assert.ok(wheelNode && tireNode, `wheel and tire nodes for ${tag} must exist`);
    const wy = (wheelNode.translation || [0, 0, 0])[1];
    const tb = meshBoundsLocal(gltf, tireNode);
    const worldMinY = wy + tb.min[1];
    assert.ok(worldMinY <= 0.0005 && worldMinY >= -0.005, `car_tire_${tag} worldMinY=${worldMinY.toFixed(4)} must touch y=0 with zero hover gap`);
  }

  // 8. Smooth beveled matte-vinyl A-pillar interior trim, sand-cast MERIDIAN 16V valve cover, and weathered dull zinc hood latch
  const pillarVinyl = matByName.get("gw_int_pillar_vinyl");
  assert.ok(pillarVinyl && pillarVinyl.normalTexture && pillarVinyl.pbrMetallicRoughness.metallicRoughnessTexture,
    "gw_int_pillar_vinyl matte-vinyl A-pillar trim material must exist with grain normal and ORM maps");
  const pillarTrims = nodeByName.get("car_pillar_trims");
  assert.ok(pillarTrims && meshVertexCount(gltf, pillarTrims) >= 2400,
    "car_pillar_trims must use smooth multi-segment beveled A-pillar trim and rounded rubber weatherstrip moldings");

  const vcAlu = matByName.get("gw_eng_valve_cover_alu");
  assert.ok(vcAlu && vcAlu.pbrMetallicRoughness.baseColorTexture && vcAlu.normalTexture && vcAlu.pbrMetallicRoughness.metallicRoughnessTexture,
    "gw_eng_valve_cover_alu must carry sand-cast aluminum color, normal, and ORM maps");
  assert.ok(matByName.has("gw_eng_alu_machined"), "gw_eng_alu_machined must exist for raised MERIDIAN 16V rib lettering");
  assert.ok(engineSrc.includes("meridian  16v"), "car_engine.py must cast raised MERIDIAN 16V rib lettering on the valve cover");

  const latchMat = matByName.get("gw_car_latch_steel");
  assert.ok(latchMat && latchMat.pbrMetallicRoughness.baseColorTexture && latchMat.normalTexture && latchMat.pbrMetallicRoughness.metallicRoughnessTexture,
    "gw_car_latch_steel must carry weathered dull zinc/grease PBR maps instead of bright untextured silver");
  assert.ok((latchMat.pbrMetallicRoughness.roughnessFactor ?? 1.0) >= 0.55,
    "gw_car_latch_steel roughness must stay weathered dull zinc >= 0.55");
});

test("open hood exterior preserves glossy clearcoat and stamped longitudinal power-bulge creases", () => {
  const { gltf, nodeByName, matByName } = parseCarGlb();
  const hoodSkin = nodeByName.get("car_hood_skin");
  assert.ok(hoodSkin, "car_hood_skin must exist");

  const paintMat = matByName.get("gw_car_paint");
  assert.ok(paintMat, "gw_car_paint material must exist");
  const coatExt = paintMat.extensions && paintMat.extensions.KHR_materials_clearcoat;
  assert.ok(coatExt, "gw_car_paint must export KHR_materials_clearcoat for glossy exterior hood reflections");
  assert.ok((coatExt.clearcoatRoughnessFactor ?? 1.0) <= 0.10,
    `gw_car_paint clearcoatRoughnessFactor (${coatExt.clearcoatRoughnessFactor}) must stay glossy <= 0.10`);

  const bodySrc = fs.readFileSync(path.join(ROOT, "tools", "blender", "car_body.py"), "utf8");
  assert.match(bodySrc, /twin longitudinal power-bulge creases/, "car_body.py must sculpt twin longitudinal hood power-bulge creases");
  assert.match(bodySrc, /for c_idx, weight in \(\(5, 0\.36\), \(9, 0\.36\), \(7, 0\.24\)\)/, "car_body.py must apply Catmull-Clark hood stamp edge creases");

  const paintSrc = fs.readFileSync(path.join(ROOT, "tools", "blender", "car_paint.py"), "utf8");
  assert.match(paintSrc, /coat = np\.where\(up > 0\.45, 0\.90, 0\.96\)/, "car_paint.py must preserve glossy top-panel clearcoat");
  assert.match(paintSrc, /metal = np\.full\(x\.shape, 0\.78/, "car_paint.py must keep high metallic flake basecoat depth >= 0.75");
  assert.match(paintSrc, /rough = np\.full\(x\.shape, 0\.21/, "car_paint.py must keep tight basecoat metallic roughness <= 0.24");
  const baseMatch = paintSrc.match(/PAINT_BASE\s*=\s*np\.array\(\[\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)\s*\]\)/);
  assert.ok(baseMatch, "car_paint.py must define PAINT_BASE linear RGB");
  const [br, bg, bb] = [Number(baseMatch[1]), Number(baseMatch[2]), Number(baseMatch[3])];
  assert.ok(bg <= 0.055 && bb / bg <= 0.65 && br < bg * 0.35,
    `PAINT_BASE (${br}, ${bg}, ${bb}) must stay deep forest-emerald without pastel teal drift`);

  const lightingSrc = fs.readFileSync(path.join(ROOT, "garage_lighting.js"), "utf8");
  assert.match(lightingSrc, /gw_car_paint_weathered_v7/, "garage_lighting.js must use v7 open-hood clearcoat value parity shader");
  assert.match(lightingSrc, /openHoodTilt\s*=\s*paintUp\s*\*\s*smoothstep\(/, "weatherCarPaint must track raised open-hood tilt from world normal");
  assert.match(lightingSrc, /metalnessFactor\s*=\s*max\(metalnessFactor/, "weatherCarPaint must boost metallic flake depth before lights_physical_fragment");
  assert.doesNotMatch(lightingSrc, /material\.clearcoat \*= 1\.0 - 0\.88 \* paintUp/, "must not strip 88% of open-hood clearcoat");
  assert.doesNotMatch(lightingSrc, /\u2014/, "zero em dashes in garage_lighting.js");
});

test("wing mirror uses silvered metallic glass, under-car exposes ribbed oil pan/drain plug/sway bar, tires are smooth, and inner bay matches forest-emerald paint", () => {
  const { gltf, nodeByName, matByName } = parseCarGlb();

  // 1. Exterior driver wing mirror glass stays crisp silvered metallic glass (metalness >= 0.96, roughness <= 0.04)
  const mirrorMat = matByName.get("gw_car_mirror_glass");
  assert.ok(mirrorMat, "gw_car_mirror_glass material must exist");
  assert.ok((mirrorMat.pbrMetallicRoughness.metallicFactor ?? 0) >= 0.96, "wing mirror glass must have metalness >= 0.96");
  assert.ok((mirrorMat.pbrMetallicRoughness.roughnessFactor ?? 1) <= 0.04, "wing mirror glass must have roughness <= 0.04");
  const mc = mirrorMat.pbrMetallicRoughness.baseColorFactor;
  assert.ok(mc[2] >= mc[1] && mc[1] >= mc[0] && mc[0] >= 0.84, `wing mirror must carry bright cool silver tint, got ${JSON.stringify(mc)}`);

  // 2. Sculpted ribbed cast-aluminum oil pan with hex drain plug sits cleanly exposed under the engine
  const oilPan = nodeByName.get("car_oil_pan");
  assert.ok(oilPan, "car_oil_pan node must exist");
  assert.ok(meshVertexCount(gltf, oilPan) >= 1200, "car_oil_pan must include sculpted cooling ribs, flange bolts, and drain plug boss");
  const opBounds = meshBoundsLocal(gltf, oilPan);
  assert.ok(opBounds.min[1] <= 0.145 && opBounds.min[1] >= 0.115,
    `car_oil_pan lower ribs (${opBounds.min[1].toFixed(3)} m) must hang cleanly visible under the front bumper`);

  // Splash apron stops ahead of the oil pan and cabin floorpan starts behind firewall so under-engine cavity is open
  const splash = nodeByName.get("splash_shield");
  const underbody = nodeByName.get("car_underbody");
  assert.ok(splash && underbody, "splash_shield and car_underbody must exist");
  assert.ok(meshBoundsLocal(gltf, splash).max[2] <= -1.62, "front splash apron must stop ahead of oil pan sump");
  assert.ok(meshBoundsLocal(gltf, underbody).min[2] >= -1.00, "cabin underbody floorpan must start behind firewall");

  // Front subframe includes sculpted lower control arms and transverse sway bar + end-links below cabin FLOOR_Y
  const subframe = nodeByName.get("car_subframe");
  assert.ok(subframe && meshVertexCount(gltf, subframe) >= 1800, "car_subframe must include lower control arms, sway bar, and end-links");
  assert.ok(meshBoundsLocal(gltf, subframe).max[1] < 0.270, "car_subframe must stay strictly below cabin FLOOR_Y");

  // 3. Front tires use high-segment circumference (segs_t >= 128) with C1-smooth contact patch
  for (const tag of ["fl", "fr"]) {
    const tire = nodeByName.get(`car_tire_${tag}`);
    assert.ok(tire && meshVertexCount(gltf, tire) >= 3400, `car_tire_${tag} must use smooth high-segment circumference`);
  }

  // 4. Engine-bay inner fender paint and hood inner paint match the deepened forest-emerald exterior clearcoat
  const engineSrc = fs.readFileSync(path.join(ROOT, "tools", "blender", "car_engine.py"), "utf8");
  const engPaintMatch = engineSrc.match(/"gw_eng_body_paint",\s*\(\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)\s*\)/);
  assert.ok(engPaintMatch, "car_engine.py must define gw_eng_body_paint base sRGB");
  const [er, eg, eb] = [Number(engPaintMatch[1]), Number(engPaintMatch[2]), Number(engPaintMatch[3])];
  assert.ok(eg <= 0.25 && eb < eg * 0.82 && er < eg * 0.60,
    `gw_eng_body_paint (${er}, ${eg}, ${eb}) must stay darkened deep forest-emerald matching exterior clearcoat`);

  const carSrc = fs.readFileSync(path.join(ROOT, "tools", "blender", "garage_car.py"), "utf8");
  assert.match(carSrc, /PAINT_BASE\s*=\s*np\.array\(\[0\.012,\s*0\.048,\s*0\.029\]\)/,
    "garage_car.py inner hood PAINT_BASE must match car_paint.py deep forest-emerald");
});

test("rearview mirror uses a single windshield-button stalk reaching the glass header and front grille uprights sit recessed and chamfered flush", () => {
  const { gltf, nodeByName } = parseCarGlb();

  // 1. Single slender rearview mirror gooseneck stalk reaches up to the top windshield frit button (y >= 1.330)
  const mirror = nodeByName.get("car_rearview_mirror");
  assert.ok(mirror, "car_rearview_mirror node must exist");
  const mb = meshBoundsLocal(gltf, mirror);
  assert.ok(mb.max[1] >= 1.330, `car_rearview_mirror stalk/button maxY (${mb.max[1].toFixed(4)} m) must reach up into the top windshield header glass`);
  assert.ok(meshVertexCount(gltf, mirror) >= 850, "car_rearview_mirror must include wedge windshield button, curved single stalk, and ball-joint boss");
  const intSrc = fs.readFileSync(path.join(ROOT, "tools", "blender", "car_interior.py"), "utf8");
  assert.match(intSrc, /windshield-button ball-joint gooseneck stalk/, "car_interior.py must build a single windshield-button ball-joint gooseneck stalk");
  assert.match(intSrc, /gw\.bm_tube\(bm,\s*stalk_pts,\s*0\.0040/, "rearview mirror stalk must use a single slender 4.0 mm radius tube");

  // 2. Exterior front grille surround uprights and grille opening sit recessed and chamfered flush with radiator core support
  const surround = nodeByName.get("car_grille_surround");
  const opening = nodeByName.get("car_grille_opening");
  const headlampL = nodeByName.get("car_headlamp_l_lens");
  assert.ok(surround && opening && headlampL, "car_grille_surround, car_grille_opening, and car_headlamp_l_lens must exist");
  const sb = meshBoundsLocal(gltf, surround);
  const ob = meshBoundsLocal(gltf, opening);
  const hb = meshBoundsLocal(gltf, headlampL);
  assert.ok(sb.max[1] <= 0.712, `car_grille_surround maxY (${sb.max[1].toFixed(4)} m) must stay flush <= 0.712 m with radiator support instead of jutting up as tabs`);
  assert.ok(ob.max[1] <= 0.712, `car_grille_opening maxY (${ob.max[1].toFixed(4)} m) must stay flush <= 0.712 m with radiator support`);
  assert.ok(sb.min[2] >= hb.min[2] + 0.002,
    `car_grille_surround front z=${sb.min[2].toFixed(4)} must stay recessed flush behind headlamp bezel z=${hb.min[2].toFixed(4)}`);
});
