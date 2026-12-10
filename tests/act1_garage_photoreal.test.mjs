import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

function parseGlbJson(glbPath) {
  const buf = fs.readFileSync(glbPath);
  assert.equal(buf.toString("ascii", 0, 4), "glTF", "GLB must start with glTF magic header");
  const version = buf.readUInt32LE(4);
  assert.equal(version, 2, "GLB must be glTF 2.0");
  const jsonLen = buf.readUInt32LE(12);
  const jsonType = buf.readUInt32LE(16);
  assert.equal(jsonType, 0x4e4f534a, "GLB chunk 0 must be JSON");
  return {
    bytes: buf.length,
    gltf: JSON.parse(buf.slice(20, 20 + jsonLen).toString("utf8")),
  };
}

function getDirSizeBytes(dirPath) {
  let total = 0;
  for (const entry of fs.readdirSync(dirPath, { withFileTypes: true })) {
    const full = path.join(dirPath, entry.name);
    if (entry.isDirectory()) total += getDirSizeBytes(full);
    else total += fs.statSync(full).size;
  }
  return total;
}

test("assets/garage.glb is <= 5.5 MB, Draco-compressed, and packs photographic PBR normal/roughness/AO maps", () => {
  const glbPath = path.join(ROOT, "assets", "garage.glb");
  assert.ok(fs.existsSync(glbPath), "assets/garage.glb must exist");

  const { bytes, gltf } = parseGlbJson(glbPath);
  const mb = bytes / (1024 * 1024);
  assert.ok(mb <= 5.5, `assets/garage.glb must be <= 5.5 MB (got ${mb.toFixed(2)} MB)`);
  assert.ok(
    Array.isArray(gltf.extensionsUsed) && gltf.extensionsUsed.includes("KHR_draco_mesh_compression"),
    "assets/garage.glb must use KHR_draco_mesh_compression"
  );

  const byName = new Map((gltf.materials || []).map((m) => [m.name, m]));
  const heroPbrMats = [
    "Mat_Oak_ButcherBlock",
    "Mat_CMU_Cinderblock",
    "Mat_Concrete_Slab",
    "Mat_Brushed_Aluminum",
    "Mat_Perforated_Pegboard",
    "Mat_Galvanized_Steel",
    "Mat_Cast_Iron",
  ];
  for (const name of heroPbrMats) {
    const mat = byName.get(name);
    assert.ok(mat, `garage.glb must include photographic PBR material ${name}`);
    assert.ok(mat.pbrMetallicRoughness && mat.pbrMetallicRoughness.baseColorTexture, `${name} must have baseColorTexture`);
    assert.ok(mat.pbrMetallicRoughness.metallicRoughnessTexture, `${name} must have metallicRoughnessTexture`);
    assert.ok(mat.normalTexture, `${name} must have Sobel-derived normalTexture`);
    assert.ok(mat.occlusionTexture, `${name} must have packed occlusionTexture`);
  }

  const contactAo = byName.get("Mat_Contact_AO");
  assert.ok(contactAo, "garage.glb must include Mat_Contact_AO for grounded prop contact shadows");
  assert.equal(contactAo.alphaMode, "BLEND", "Mat_Contact_AO must use BLEND alpha mode");

  const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, "assets", "garage_manifest.json"), "utf8"));
  assert.ok(manifest.pbrPhotographic && manifest.pbrPhotographic.sobelNormalDerived === true, "Manifest must record Sobel normal derivation");
  assert.ok(manifest.pbrPhotographic.contactAoGrounded === true, "Manifest must record grounded contact AO");
  assert.ok(manifest.objects && manifest.objects.garage_contact_ao, "Manifest must include garage_contact_ao object");
});

test("All 4 real photographic PBR plates exist in assets/pbr_plates/ with valid JPEG headers", () => {
  const plates = [
    "oak_workbench_wood.jpg",
    "cinderblock_garage_wall.jpg",
    "epoxy_concrete_floor.jpg",
    "cnc_brushed_steel.jpg",
  ];
  for (const name of plates) {
    const full = path.join(ROOT, "assets", "pbr_plates", name);
    assert.ok(fs.existsSync(full), `Missing photographic PBR plate ${name}`);
    const header = fs.readFileSync(full).subarray(0, 3);
    assert.equal(header[0], 0xff, `${name} must start with JPEG SOI 0xFF`);
    assert.equal(header[1], 0xd8, `${name} must start with JPEG SOI 0xD8`);
    assert.equal(header[2], 0xff, `${name} must have JPEG marker 0xFF`);
  }
});

test("game.html wires WebGL2 4x MSAA EffectComposer, max anisotropy, and chiaroscuro banker's-lamp lighting", () => {
  const html = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");

  assert.match(html, /WebGLMultisampleRenderTarget/, "game.html must construct WebGL2 WebGLMultisampleRenderTarget");
  assert.match(html, /samples:\s*4/, "game.html must configure samples: 4 MSAA");
  assert.match(html, /THREE\.HalfFloatType/, "game.html must configure HDR HalfFloatType on MSAA render target");
  assert.match(html, /disposeComposer\s*\(/, "game.html must cleanly dispose MSAA EffectComposer resources");

  assert.match(html, /renderer\.capabilities\.getMaxAnisotropy\(\)/, "game.html must query hardware max anisotropy");
  assert.match(html, /tex\.generateMipmaps\s*=\s*true/, "game.html must enable mipmap generation on GLB textures");
  assert.match(html, /tex\.minFilter\s*=\s*THREE\.LinearMipmapLinearFilter/, "game.html must enable trilinear filtering on GLB textures");

  // Dramatic chiaroscuro midnight lighting check: HemisphereLight intensity <= 0.24 + cool moonlight rim
  const hemiMatch = html.match(/const\s+hemiLight\s*=\s*new\s+THREE\.HemisphereLight\([^,]+,[^,]+,\s*([0-9.]+)\)/);
  assert.ok(hemiMatch, "game.html must define Act 1 HemisphereLight");
  const hemiIntensity = parseFloat(hemiMatch[1]);
  assert.ok(hemiIntensity > 0 && hemiIntensity <= 0.24, `Midnight HemisphereLight intensity must be <= 0.24 (got ${hemiIntensity})`);
  assert.match(html, /const\s+moonRimLight\s*=\s*new\s+THREE\.SpotLight\(/, "game.html must define cool moonlight rim light across cinderblock wall");
});

test("Strict hygiene holds across modified files and built dist/ stays <= 24 MB", () => {
  const checkedFiles = [
    "game.html",
    "tools/blender/garage.py",
    "tests/act1_garage_photoreal.test.mjs",
  ];
  const britRegex = new RegExp(
    [
      "colo" + "ur",
      "cent" + "re",
      "\\bgr" + "ey\\b",
      "defe" + "nce",
      "behavi" + "our",
      "favo" + "ur",
      "armo" + "ur",
      "trave" + "lled",
      "cance" + "lled",
      "organi" + "s(e|ing|ation)",
      "reali" + "s(e|ing)",
      "analy" + "s(e|ing)\\b",
      "lice" + "nce",
      "neighb" + "our",
      "hono" + "ur",
      "alumi" + "nium",
    ].join("|"),
    "i"
  );
  const borderLeftRe = new RegExp("border-" + "left\\s*:", "i");

  for (const rel of checkedFiles) {
    const txt = fs.readFileSync(path.join(ROOT, rel), "utf8");
    assert.ok(!txt.includes("\u2014"), `${rel} must contain zero em dashes`);
    if (rel === "game.html") {
      assert.ok(!borderLeftRe.test(txt), "game.html must contain zero border-left stripes");
    }
    if (rel !== "build.sh") {
      assert.ok(!britRegex.test(txt), `${rel} must use American English only`);
    }
  }

  const distDir = path.join(ROOT, "dist");
  assert.ok(fs.existsSync(distDir), "dist/ must be built");
  assert.ok(!fs.existsSync(path.join(distDir, "assets", "pbr_plates")), "dist/assets/pbr_plates must be excluded from runtime bundle");
  const distMb = getDirSizeBytes(distDir) / (1024 * 1024);
  assert.ok(distMb <= 24.0, `dist/ must stay <= 24 MB (got ${distMb.toFixed(2)} MB)`);
});
