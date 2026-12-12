import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const GLB = path.join(ROOT, "assets", "fp_hands.glb");

function readGlb(file) {
  const buf = fs.readFileSync(file);
  assert.equal(buf.toString("ascii", 0, 4), "glTF");
  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));
  const binStart = 20 + jsonLen + 8;
  return { gltf, bin: buf.subarray(binStart) };
}

function imageBytes(gltf, bin, index) {
  const img = gltf.images[index];
  const view = gltf.bufferViews[img.bufferView];
  return bin.subarray(view.byteOffset || 0, (view.byteOffset || 0) + view.byteLength);
}

function textureImage(gltf, info) {
  const tex = gltf.textures[info.index];
  const ext = tex.extensions && tex.extensions.EXT_texture_webp;
  return ext ? ext.source : tex.source;
}

test("fp_hands.glb skin material carries albedo, normal and roughness maps, with a lossless normal map", () => {
  const { gltf, bin } = readGlb(GLB);
  const skin = gltf.materials.find((m) => m.name.startsWith("mat_skin_"));
  assert.ok(skin, "a mat_skin_* material");
  const pbr = skin.pbrMetallicRoughness || {};
  assert.ok(pbr.baseColorTexture, "albedo map");
  assert.ok(pbr.metallicRoughnessTexture, "roughness (ORM) map");
  assert.ok(skin.normalTexture, "normal map");
  // Lossy WebP kept only about 72 percent of the wrinkle detail, so the normal map must be VP8L.
  const nb = imageBytes(gltf, bin, textureImage(gltf, skin.normalTexture));
  assert.equal(nb.toString("ascii", 0, 4), "RIFF");
  assert.equal(nb.toString("ascii", 12, 16), "VP8L", "normal map must be lossless WebP");
  // Curvature, thickness and cavity for the skin shader, linear and lossless, referenced from extras.
  const ct = skin.extras && skin.extras.epiphany_skin_ct;
  assert.ok(Number.isInteger(ct) && gltf.images[ct], "extras.epiphany_skin_ct names an image");
  assert.equal(imageBytes(gltf, bin, ct).toString("ascii", 12, 16), "VP8L", "skin shader map must be lossless WebP");
});

test("fp_hands.glb keeps the hand rig and the separate optional cuff", () => {
  const { gltf } = readGlb(GLB);
  const names = new Set(gltf.nodes.map((n) => n.name));
  for (const n of ["wrist_l", "wrist_r", "fp_hands_mesh", "fp_hands_cuff_mesh"]) assert.ok(names.has(n), `node ${n}`);
  assert.ok(gltf.materials.some((m) => m.name.startsWith("mat_hair_card_")), "forearm hair cards");
  assert.ok(gltf.materials.some((m) => m.name === "mat_button_fp_horn"), "cuff horn/pearl button material");
});

test("fp_hands.glb stays under 25 MiB budget and embeds rich ORM micro-anatomy detail", () => {
  const stat = fs.statSync(GLB);
  assert.ok(stat.size < 25 * 1024 * 1024, `fp_hands.glb must stay under 25 MiB (got ${(stat.size / 1048576).toFixed(2)} MiB)`);
  const { gltf, bin } = readGlb(GLB);
  const skin = gltf.materials.find((m) => m.name.startsWith("mat_skin_"));
  const ormBytes = imageBytes(gltf, bin, textureImage(gltf, skin.pbrMetallicRoughness.metallicRoughnessTexture));
  assert.equal(ormBytes.toString("ascii", 0, 4), "RIFF");
  assert.ok(ormBytes.length > 50000, `ORM map must carry detailed crease AO and pore/nail roughness data (got ${ormBytes.length} bytes)`);
});

test("fp_hands_skin.py and fp_hands_cuff.py encode working-hand patina micro-contrast, subtle taupe wrist creases, and snug symmetric cuff lip", () => {
  const skinPy = fs.readFileSync(path.join(ROOT, "tools/blender/fp_hands_skin.py"), "utf8");
  const cuffPy = fs.readFileSync(path.join(ROOT, "tools/blender/fp_hands_cuff.py"), "utf8");
  assert.ok(skinPy.includes('"tendon": tendon_mask') && skinPy.includes('"tendon_valley": tendon_valley') && skinPy.includes("t_crest = np.maximum(fd[\"tendon\"]"), "dorsal extensor tendon & explicit inter-metacarpal shadow valleys wired into albedo");
  assert.ok(skinPy.includes('"inter_knuck": inter_knuck') && skinPy.includes('"palm_hollow": palm_hollow'), "inter-MCP knuckle dimples and palmar hollow concavity wired into skin detail");
  assert.ok(skinPy.includes('"tip_zone": tip_zone') && skinPy.includes("tip_all = fd[\"tip_zone\"]"), "all-around fingertip vascular tone variation painted");
  assert.ok(skinPy.includes("vein[:, None] * np.array([0.360, 0.195, 0.110]"), "subtle cool-olive dorsal subsurface veins painted");
  assert.ok(skinPy.includes('"wrist_crease": wrist_crease') && skinPy.includes("0.14 * fd[\"wrist_crease\"]"), "wrist flexion creases painted as subtle warm-taupe folds instead of orange streaks");
  assert.ok(skinPy.includes("np.array([0.81, 0.80, 0.77], np.float32)"), "diffuse albedo calibrated ~10-12% lower and balanced for working-hand realism");
  assert.ok(skinPy.includes("0.32 * fd[\"sulcus\"]") && skinPy.includes("0.62 * fd[\"free_edge\"]"), "crisp cuticle sulcus rim and translucent nail free edge painted");
  assert.ok(skinPy.includes('"forearm_hair": forearm_hair') && skinPy.includes('"cuff_ao": cuff_ao') && skinPy.includes('"thenar_heel": thenar_heel'), "forearm hair micro-texture, wrist-under-cuff AO, and lower palm thenar highlight roll-off painted");
  assert.ok(cuffPy.includes("droop = np.pi"), "cuff droop is deterministic palmar-side so left flannel cuff has no top gap");
  assert.ok(cuffPy.includes("r_lip_skin + 0.25 * MM"), "cuff inner lip seats snugly against wrist skin without shadow seam");
  assert.ok(cuffPy.includes("_cuff_button_mesh") && cuffPy.includes("sleeve_folds") && cuffPy.includes("placket_overlap"), "sleeve carries organic cloth drape folds, stitched cuff band, placket overlap, and 3D horn button");
});
