import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

const globe = require("../globe_map_3d.js");
const globeSrc = fs.readFileSync(path.join(ROOT, "globe_map_3d.js"), "utf8");
const oemUiSrc = fs.readFileSync(path.join(ROOT, "oem_ui.js"), "utf8");
const gameHtmlSrc = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
const buildShSrc = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");
const genPySrc = fs.readFileSync(path.join(ROOT, "tools/art/generate_earth_textures.py"), "utf8");

test("All 4 satellite Earth PBR WebP textures exist, have valid RIFF/WEBP headers, and stay <= 2.5 MB total", () => {
  const expected = [
    "earth_albedo.webp",
    "earth_normal.webp",
    "earth_rough_night.webp",
    "earth_clouds.webp"
  ];
  let totalBytes = 0;
  for (const name of expected) {
    const full = path.join(ROOT, "assets", name);
    assert.ok(fs.existsSync(full), `Missing satellite texture: assets/${name}`);
    const buf = fs.readFileSync(full);
    assert.ok(buf.length > 16 * 1024, `Texture assets/${name} unexpectedly tiny (${buf.length} bytes)`);
    assert.equal(buf.subarray(0, 4).toString("ascii"), "RIFF", `assets/${name} missing RIFF header`);
    assert.equal(buf.subarray(8, 12).toString("ascii"), "WEBP", `assets/${name} missing WEBP signature`);
    totalBytes += buf.length;
  }
  const maxBytes = 2.5 * 1024 * 1024;
  assert.ok(
    totalBytes <= maxBytes,
    `Earth PBR WebP textures total ${(totalBytes / (1024 * 1024)).toFixed(2)} MB, exceeding 2.50 MB budget`
  );
});

test("Accurate lat/lon-to-3D spherical math maps all 4 plants, 4 OEMs, and elevated great-circle arcs cleanly", () => {
  const plants = globe.PLANT_GEO_COORDS;
  const oems = globe.OEM_GEO_COORDS;

  // Verify exact real-world coordinates for all 4 plants
  assert.equal(plants.detroit_hq.lat, 42.33);
  assert.equal(plants.detroit_hq.lon, -83.05);
  assert.equal(plants.stuttgart_annex.lat, 48.78);
  assert.equal(plants.stuttgart_annex.lon, 9.18);
  assert.equal(plants.aichi_lean.lat, 35.18);
  assert.equal(plants.aichi_lean.lon, 136.91);
  assert.equal(plants.monterrey_giga.lat, 25.69);
  assert.equal(plants.monterrey_giga.lon, -100.32);

  // Verify all 4 OEM customer hubs exist with valid coordinates
  assert.deepEqual(Object.keys(oems).sort(), ["apex_volt", "bavaria", "kuroda", "meridian"]);

  // Verify exact unit-sphere cardinal points matching Three.js SphereGeometry UV mapping
  const eqPrime = globe.latLonToVec3(0, 0, 1.0);
  assert.ok(Math.abs(eqPrime.x - 1) < 1e-6 && Math.abs(eqPrime.y) < 1e-6 && Math.abs(eqPrime.z) < 1e-6);

  const northPole = globe.latLonToVec3(90, 0, 1.0);
  assert.ok(Math.abs(northPole.y - 1) < 1e-6 && Math.hypot(northPole.x, northPole.z) < 1e-6);

  const americasEq = globe.latLonToVec3(0, -90, 1.0);
  assert.ok(Math.abs(americasEq.z - 1) < 1e-6 && Math.abs(americasEq.x) < 1e-6);

  const asiaEq = globe.latLonToVec3(0, 90, 1.0);
  assert.ok(Math.abs(asiaEq.z + 1) < 1e-6 && Math.abs(asiaEq.x) < 1e-6);

  // Verify all 8 markers sit accurately on the sphere and in the right geographic octants
  for (const marker of [...Object.values(plants), ...Object.values(oems)]) {
    const v = globe.latLonToVec3(marker.lat, marker.lon, 1.0);
    const norm = Math.hypot(v.x, v.y, v.z);
    assert.ok(Math.abs(norm - 1.0) < 1e-6, `${marker.id} norm must equal 1.0`);
    assert.ok(v.y > 0, `${marker.id} is in Northern Hemisphere (+Y)`);
  }

  // Detroit (-83W) & Monterrey (-100W) are Western Hemisphere (+Z); Stuttgart (+9E) & Aichi (+137E) are Eastern (-Z)
  assert.ok(globe.latLonToVec3(plants.detroit_hq.lat, plants.detroit_hq.lon, 1).z > 0);
  assert.ok(globe.latLonToVec3(plants.monterrey_giga.lat, plants.monterrey_giga.lon, 1).z > 0);
  assert.ok(globe.latLonToVec3(plants.stuttgart_annex.lat, plants.stuttgart_annex.lon, 1).z < 0);
  assert.ok(globe.latLonToVec3(plants.aichi_lean.lat, plants.aichi_lean.lon, 1).z < 0);

  // Shortest longitude wrap-around across dateline (e.g. -100W to +137E should travel -123 deg westward!)
  const dLon = globe.shortestLonDelta(-100, 137);
  assert.equal(dLon, -123);

  // Elevated great-circle arc Detroit -> Stuttgart lifts cleanly above sphere surface and peaks at midpoint
  const arc = globe.buildGreatCircleArcPoints(
    plants.detroit_hq.lat,
    plants.detroit_hq.lon,
    plants.stuttgart_annex.lat,
    plants.stuttgart_annex.lon,
    40
  );
  assert.equal(arc.length, 41);
  const startR = Math.hypot(arc[0].x, arc[0].y, arc[0].z);
  const midR = Math.hypot(arc[20].x, arc[20].y, arc[20].z);
  const endR = Math.hypot(arc[40].x, arc[40].y, arc[40].z);
  assert.ok(startR > 1.0 && startR < 1.02);
  assert.ok(endR > 1.0 && endR < 1.02);
  assert.ok(midR > 1.15, `Midpoint orbital altitude should lift well above Earth radius, got ${midR}`);
});

test("globe_map_3d.js lifecycle, oem_ui.js integration, game.html script tag, build.sh bundling, and hygiene hold", () => {
  // Script & build wiring
  assert.ok(gameHtmlSrc.includes('<script src="globe_map_3d.js"></script>'), "game.html must load globe_map_3d.js");
  assert.ok(buildShSrc.includes("cp globe_map_3d.js dist/globe_map_3d.js"), "build.sh must copy globe_map_3d.js");
  assert.ok(buildShSrc.includes("cp assets/earth_*.webp dist/assets/"), "build.sh must copy assets/earth_*.webp");

  // Clean WebGL lifecycle & zero-leak disposal guarantees
  assert.ok(globeSrc.includes("cancelAnimationFrame"), "globe_map_3d.js must cancel RAF on dispose");
  assert.ok(globeSrc.includes("forceContextLoss"), "globe_map_3d.js must release WebGL context on dispose");
  assert.ok(globeSrc.includes("renderer.dispose()"), "globe_map_3d.js must call renderer.dispose()");
  assert.ok(globeSrc.includes("resizeObserver.disconnect()"), "globe_map_3d.js must disconnect ResizeObserver");
  assert.ok(globeSrc.includes("THREE.ACESFilmicToneMapping"), "globe_map_3d.js must use ACES Filmic tone mapping");

  // oem_ui.js wiring
  assert.ok(oemUiSrc.includes("EPIPHANY_GLOBE_MAP_3D"), "oem_ui.js must wire EPIPHANY_GLOBE_MAP_3D");
  assert.ok(oemUiSrc.includes("disposeGlobe()"), "oem_ui.js must dispose globe on close/destroy/tab switch");
  assert.ok(oemUiSrc.includes("focusPlant"), "oem_ui.js must slerp globe camera to focused plant");

  // Zero narration
  assert.equal(globeSrc.includes("playVoice"), false, "globe_map_3d.js must never call playVoice");

  // Strict hygiene: zero em dashes, zero border-left stripes, American English only
  const selfSrc = fs.readFileSync(path.join(ROOT, "tests/hyperreal_3d_globe.test.mjs"), "utf8");
  const borderLeftRe = new RegExp("border-" + "left\\s*:", "i");
  const britRe = new RegExp(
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
      "alumi" + "nium"
    ].join("|"),
    "i"
  );

  const targets = [
    ["globe_map_3d.js", globeSrc],
    ["oem_ui.js", oemUiSrc],
    ["game.html", gameHtmlSrc],
    ["tools/art/generate_earth_textures.py", genPySrc],
    ["tests/hyperreal_3d_globe.test.mjs", selfSrc]
  ];
  for (const [name, src] of targets) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
    assert.equal(borderLeftRe.test(src), false, `${name} must contain ZERO border-left stripes`);
    assert.equal(britRe.test(src), false, `${name} must use American English only`);
  }
});

test("Built dist/ includes bundled earth_*.webp textures and globe_map_3d.js within 24 MB cap", () => {
  const distDir = path.join(ROOT, "dist");
  if (!fs.existsSync(distDir)) return;
  assert.ok(fs.existsSync(path.join(distDir, "globe_map_3d.js")), "dist/globe_map_3d.js must exist");
  for (const name of ["earth_albedo.webp", "earth_normal.webp", "earth_rough_night.webp", "earth_clouds.webp"]) {
    assert.ok(fs.existsSync(path.join(distDir, "assets", name)), `dist/assets/${name} must exist`);
  }
  function walkBytes(dir) {
    let sum = 0;
    for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, ent.name);
      sum += ent.isDirectory() ? walkBytes(p) : fs.statSync(p).size;
    }
    return sum;
  }
  const distBytes = walkBytes(distDir);
  assert.ok(
    distBytes <= 24 * 1024 * 1024,
    `dist/ size ${(distBytes / (1024 * 1024)).toFixed(2)} MB exceeds 24 MB cap`
  );
});
