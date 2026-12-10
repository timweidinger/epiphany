import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const require = createRequire(import.meta.url);
const LOOKDEV = require("../epiphany_lookdev.js");

const IBL_FILES = [
  { preset: "garage", file: "ibl_garage_night.hdr" },
  { preset: "depot_lot", file: "ibl_depot_sunrise.hdr" },
  { preset: "boardroom", file: "ibl_detroit_boardroom.hdr" },
  { preset: "factory", file: "ibl_factory_floor.hdr" }
];

function getDirSizeBytes(dirPath) {
  let total = 0;
  for (const entry of fs.readdirSync(dirPath, { withFileTypes: true })) {
    const full = path.join(dirPath, entry.name);
    if (entry.isDirectory()) total += getDirSizeBytes(full);
    else total += fs.statSync(full).size;
  }
  return total;
}

test("All 4 CC0 Radiance .hdr IBL assets exist with valid headers and compact RLE size <= 1.0 MiB", () => {
  const iblDir = path.join(ROOT, "assets", "ibl");
  assert.ok(fs.existsSync(iblDir), "assets/ibl directory must exist");

  let totalBytes = 0;
  for (const entry of IBL_FILES) {
    const full = path.join(iblDir, entry.file);
    assert.ok(fs.existsSync(full), `Missing HDR IBL asset: ${entry.file}`);
    const buf = fs.readFileSync(full);
    totalBytes += buf.length;
    assert.ok(buf.length > 64 * 1024, `${entry.file} must be a real Radiance HDRI (> 64 KB)`);
    assert.ok(buf.length <= 280 * 1024, `${entry.file} must stay <= 280 KB (got ${(buf.length / 1024).toFixed(1)} KB)`);
    const head = buf.subarray(0, 128).toString("ascii");
    assert.ok(head.startsWith("#?RADIANCE"), `${entry.file} must start with #?RADIANCE magic header`);
    assert.ok(head.includes("FORMAT=32-bit_rle_rgbe"), `${entry.file} must declare 32-bit_rle_rgbe format`);
  }

  assert.ok(
    totalBytes <= 1024 * 1024,
    `Total HDR IBL size must stay <= 1.0 MiB (got ${(totalBytes / 1024).toFixed(1)} KB)`
  );
});

test("parseRadianceHdr decodes all 4 real .hdr assets with true HDR peak luminance > 5.0 and >= 12 EV dynamic range", () => {
  assert.equal(typeof LOOKDEV.parseRadianceHdr, "function");

  for (const entry of IBL_FILES) {
    const cfg = LOOKDEV.IBL_PRESETS[entry.preset];
    assert.ok(cfg, `Missing IBL preset: ${entry.preset}`);
    assert.equal(cfg.url, `assets/ibl/${entry.file}`);

    const raw = fs.readFileSync(path.join(ROOT, "assets", "ibl", entry.file));
    const parsed = LOOKDEV.parseRadianceHdr(raw, {
      exposureScale: cfg.hdrExposure,
      maxRadiance: cfg.maxRadiance
    });

    assert.equal(parsed.width, 384, `${entry.file} width must be 384`);
    assert.equal(parsed.height, 192, `${entry.file} height must be 192`);
    assert.equal(parsed.data.length, 384 * 192 * 4);
    assert.ok(parsed.data instanceof Float32Array);
    assert.ok(
      parsed.rawPeakLuminance > 50.0,
      `${entry.file} raw linear peak luminance must exceed 50.0 (got ${parsed.rawPeakLuminance.toFixed(2)})`
    );
    assert.ok(
      parsed.peakLuminance > 5.0,
      `${entry.file} decoded peak luminance must exceed 5.0 (got ${parsed.peakLuminance.toFixed(2)})`
    );
    assert.ok(
      parsed.peakLuminance <= cfg.maxRadiance + 1e-4,
      `${entry.file} decoded peak luminance must respect maxRadiance clamp (${cfg.maxRadiance})`
    );
    assert.ok(
      parsed.evRange >= 12.0,
      `${entry.file} must preserve >= 12 EV dynamic range (got ${parsed.evRange.toFixed(1)} EV)`
    );
    assert.ok(
      parsed.meanLuminance > 0.15 && parsed.meanLuminance < 2.0,
      `${entry.file} mean linear luminance must stay physically balanced (got ${parsed.meanLuminance.toFixed(3)})`
    );

    // Every channel must be finite and non-negative, alpha = 1.0
    for (let i = 0; i < parsed.data.length; i += 4) {
      assert.ok(Number.isFinite(parsed.data[i]) && parsed.data[i] >= 0);
      assert.ok(Number.isFinite(parsed.data[i + 1]) && parsed.data[i + 1] >= 0);
      assert.ok(Number.isFinite(parsed.data[i + 2]) && parsed.data[i + 2] >= 0);
      assert.equal(parsed.data[i + 3], 1.0);
    }
  }
});

test("parseRadianceHdr preserves warm sun chromaticity under clamping, flips -Y to WebGL zenith, and rejects corrupt buffers", () => {
  // Build a tiny 2x2 uncompressed Radiance HDR:
  // Top row (y=0 in file -> zenith y=1 in WebGL): golden sun with exp=140 -> R~2048, G~1024, B~256
  // Bottom row (y=1 in file -> floor y=0 in WebGL): dark neutral floor with exp=125 -> ~0.06
  const header = Buffer.from("#?RADIANCE\nFORMAT=32-bit_rle_rgbe\nEXPOSURE=1\n\n-Y 2 +X 2\n", "ascii");
  const pixels = Buffer.from([
    // Top row (sun): R=255, G=128, B=32, E=140 -> scale = 2^(4) = 16 -> R=4088, G=2056, B=520
    255, 128, 32, 140,
    255, 128, 32, 140,
    // Bottom row (floor): R=64, G=64, B=64, E=126 -> scale = 2^(-10) -> ~0.063
    64, 64, 64, 126,
    64, 64, 64, 126
  ]);
  const buf = Buffer.concat([header, pixels]);
  const parsed = LOOKDEV.parseRadianceHdr(buf, { maxRadiance: 64.0 });

  assert.equal(parsed.width, 2);
  assert.equal(parsed.height, 2);

  // Row 0 in output Float32Array is nadir/floor (dark)
  assert.ok(parsed.data[0] < 0.1, `Floor row must be dark (got ${parsed.data[0]})`);

  // Row 1 in output Float32Array is zenith/sun (clamped to 64.0 while preserving R > G > B)
  const sunIdx = 2 * 4;
  const sr = parsed.data[sunIdx];
  const sg = parsed.data[sunIdx + 1];
  const sb = parsed.data[sunIdx + 2];
  assert.ok(Math.abs(sr - 64.0) < 0.01, `Clamped peak channel R must equal 64.0 (got ${sr})`);
  assert.ok(sr > sg && sg > sb && sb > 5.0, `Golden sun ratio R > G > B must survive clamping (${sr}, ${sg}, ${sb})`);

  // Corrupt buffer must throw cleanly
  assert.throws(() => LOOKDEV.parseRadianceHdr(Buffer.from("NOT_AN_HDR_FILE_DATA")));
});

test("expandSrgbPixelToHdrLinear keeps dark/mid pixels linear (<= 1.0) and expands bright light sources (>= 5.0 nits)", () => {
  assert.equal(typeof LOOKDEV.expandSrgbPixelToHdrLinear, "function");

  const black = LOOKDEV.expandSrgbPixelToHdrLinear(0, 0, 0);
  assert.deepEqual(black, [0, 0, 0]);

  const mid = LOOKDEV.expandSrgbPixelToHdrLinear(0.5, 0.5, 0.5);
  const expectedMid = Math.pow(0.5, 2.2);
  assert.ok(Math.abs(mid[0] - expectedMid) < 1e-6, "Midtone 0.5 must follow pow(c, 2.2)");
  assert.ok(mid[0] <= 1.0 && mid[1] <= 1.0 && mid[2] <= 1.0, "Midtones must remain <= 1.0");

  const knee = LOOKDEV.expandSrgbPixelToHdrLinear(0.78, 0.78, 0.78);
  assert.ok(knee[0] > 0.50 && knee[0] <= 0.65, `Knee 0.78 must stay in diffuse linear range (got ${knee[0]})`);

  const white98 = LOOKDEV.expandSrgbPixelToHdrLinear(0.98, 0.98, 0.98);
  assert.ok(white98[0] >= 5.0 && white98[1] >= 5.0 && white98[2] >= 5.0, `0.98 white must reach >= 5.0 nits (got ${white98[0]})`);

  for (const presetName of ["garage", "depot_lot", "boardroom", "factory"]) {
    const cfg = LOOKDEV.IBL_PRESETS[presetName];
    assert.ok(cfg, `Missing IBL preset: ${presetName}`);
    const p98 = LOOKDEV.expandSrgbPixelToHdrLinear(0.98, 0.98, 0.98, cfg.hdrBoost);
    const p100 = LOOKDEV.expandSrgbPixelToHdrLinear(1.0, 1.0, 1.0, cfg.hdrBoost);
    assert.ok(p98[0] >= 5.0, `${presetName} 0.98 white must expand to >= 5.0 HDR nits (got ${p98[0]})`);
    assert.ok(
      p100[0] >= 6.5 && p100[0] <= 11.0,
      `${presetName} peak HDR intensity must sit in 6.5x-11.0x (got ${p100[0]})`
    );
  }

  const sun = LOOKDEV.expandSrgbPixelToHdrLinear(1.0, 0.92, 0.76, 8.5);
  assert.ok(sun[0] > sun[1] && sun[1] > sun[2] && sun[0] > 2.5, "Warm light source must preserve color ratio during HDR boost");
});

test("loadPhotographicIBL fetches real .hdr, builds FloatType PMREM, exposes trueHdrIbl/iblEvRange, and disposes cleanly", async () => {
  const events = [];
  let createdDataTex = null;
  let requestedUrl = null;
  let resolveFetch = null;

  class MockDataTexture {
    constructor(data, width, height, format, type) {
      this.data = data;
      this.width = width;
      this.height = height;
      this.format = format;
      this.type = type;
      createdDataTex = this;
      events.push("createDataTexture");
    }
    dispose() {
      events.push("disposeDataTexture");
    }
  }

  class MockPMREMGenerator {
    constructor() {
      events.push("createPMREM");
    }
    compileEquirectangularShader() {
      events.push("compileEquirect");
    }
    fromEquirectangular(tex) {
      assert.equal(tex, createdDataTex);
      events.push("fromEquirectangular");
      return {
        texture: { isTexture: true, name: "PMREM.trueHdr" },
        dispose() { events.push("disposeEnvRT"); }
      };
    }
    dispose() {
      events.push("disposePMREM");
    }
  }

  const mockTHREE = {
    DataTexture: MockDataTexture,
    PMREMGenerator: MockPMREMGenerator,
    RGBAFormat: 1023,
    FloatType: 1015,
    EquirectangularReflectionMapping: 303,
    LinearFilter: 1006,
    NearestFilter: 1003,
    LinearEncoding: 3000
  };

  let curRt = null;
  const mockRenderer = {
    extensions: { get: (n) => n === "OES_texture_float_linear" },
    toneMapping: 0,
    outputEncoding: 3000,
    autoClear: true,
    getRenderTarget: () => curRt,
    setRenderTarget: (rt) => { curRt = rt; }
  };

  const fallbackEnv = { isTexture: true, name: "fallback" };
  const mockScene = { environment: fallbackEnv, userData: {} };
  let readyFired = false;

  const realHdrBuf = fs.readFileSync(path.join(ROOT, "assets", "ibl", "ibl_factory_floor.hdr"));
  const arrayBuf = realHdrBuf.buffer.slice(realHdrBuf.byteOffset, realHdrBuf.byteOffset + realHdrBuf.byteLength);

  const mockFetch = (url) => {
    requestedUrl = url;
    return new Promise((resolve) => {
      resolveFetch = () => resolve({
        ok: true,
        status: 200,
        arrayBuffer: () => Promise.resolve(arrayBuf)
      });
    });
  };

  globalThis.__epiphanyLookdev = { preset: "factory", photoIblLoaded: false, iblPreset: "factory" };

  let readyResolve;
  const readyPromise = new Promise((r) => { readyResolve = r; });

  const handle = LOOKDEV.loadPhotographicIBL({
    THREE: mockTHREE,
    renderer: mockRenderer,
    scene: mockScene,
    preset: "factory",
    fetch: mockFetch,
    onReady() {
      readyFired = true;
      readyResolve();
    }
  });

  // Flush microtask so mockFetch runs
  await Promise.resolve();
  assert.equal(requestedUrl, "assets/ibl/ibl_factory_floor.hdr");
  assert.equal(handle.isLoaded(), false, "Must stay on synchronous fallback before async .hdr resolves");
  assert.equal(mockScene.environment, fallbackEnv, "Synchronous fallback remains active until .hdr resolves");

  resolveFetch();
  await readyPromise;

  assert.equal(readyFired, true, "onReady callback must fire after PMREM generation");
  assert.equal(handle.isLoaded(), true, "Handle must report loaded after PMREM generation");
  assert.equal(handle.trueHdrIbl, true, "Handle must expose trueHdrIbl=true for Radiance .hdr");
  assert.ok(handle.iblEvRange >= 12.0, `Handle must expose real iblEvRange >= 12 (got ${handle.iblEvRange})`);
  assert.ok(handle.peakLuminance > 5.0, `Handle must expose true HDR peakLuminance > 5.0 (got ${handle.peakLuminance})`);
  assert.equal(mockScene.environment, handle.texture, "scene.environment must swap to true HDR PMREM texture");
  assert.equal(mockScene.userData.__photoIblTex, handle.texture);
  assert.equal(mockScene.userData.__trueHdrIbl, true);
  assert.equal(globalThis.__epiphanyLookdev.photoIblLoaded, true);
  assert.equal(globalThis.__epiphanyLookdev.trueHdrIbl, true);
  assert.ok(globalThis.__epiphanyLookdev.iblEvRange >= 12.0);
  assert.equal(globalThis.__epiphanyLookdev.iblPreset, "factory");

  assert.equal(createdDataTex.type, mockTHREE.FloatType);
  assert.equal(createdDataTex.format, mockTHREE.RGBAFormat);
  assert.equal(createdDataTex.mapping, mockTHREE.EquirectangularReflectionMapping);
  assert.equal(createdDataTex.minFilter, mockTHREE.LinearFilter);
  assert.equal(createdDataTex.width, 384);
  assert.equal(createdDataTex.height, 192);

  assert.ok(events.includes("disposeDataTexture"), "Temporary DataTexture must be disposed immediately");
  assert.ok(events.includes("disposePMREM"), "Temporary PMREMGenerator must be disposed immediately");

  // Idempotent teardown restores previous environment and disposes envRT exactly once
  handle.dispose();
  handle.dispose();
  assert.equal(events.filter((e) => e === "disposeEnvRT").length, 1, "envRT must be disposed exactly once");
  assert.equal(mockScene.environment, fallbackEnv, "Teardown must restore prior scene.environment cleanly");
  assert.equal(mockScene.userData.__photoIblTex, undefined);
  assert.equal(mockScene.userData.__trueHdrIbl, undefined);
});

test("build.sh bundles dist/assets/ibl/*.hdr, dist/ stays <= 24.0 MiB, and strict hygiene holds", () => {
  const buildSh = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");
  assert.ok(buildSh.includes("dist/assets/ibl"), "build.sh must copy assets/ibl/ into dist/assets/ibl/");

  const distDir = path.join(ROOT, "dist");
  assert.ok(fs.existsSync(distDir), "dist/ must be built");
  for (const entry of IBL_FILES) {
    const dest = path.join(distDir, "assets", "ibl", entry.file);
    assert.ok(fs.existsSync(dest), `dist/assets/ibl/${entry.file} must be bundled`);
  }

  const distBytes = getDirSizeBytes(distDir);
  assert.ok(
    distBytes <= 25165824,
    `dist/ must stay <= 24.0 MiB (25,165,824 bytes), got ${distBytes} bytes (${(distBytes / (1024 * 1024)).toFixed(2)} MiB)`
  );

  const britRegex = new RegExp(
    [
      "col" + "our",
      "cen" + "tre",
      "\\bgr" + "ey\\b",
      "def" + "ence",
      "behav" + "iour",
      "fav" + "our",
      "arm" + "our",
      "trav" + "elled",
      "can" + "celled",
      "organ" + "is(e|ing|ation)",
      "real" + "is(e|ing)",
      "anal" + "ys(e|ing)\\b",
      "lic" + "ence",
      "neigh" + "bour",
      "hon" + "our"
    ].join("|"),
    "i"
  );
  const borderLeftRe = new RegExp("border-" + "left\\s*:", "i");

  for (const rel of ["epiphany_lookdev.js", "game.html", "depot_lot_3d.js", "pitch_room_3d.js", "factory_3d.js", "tests/hdri_ibl_engine.test.mjs"]) {
    const txt = fs.readFileSync(path.join(ROOT, rel), "utf8");
    assert.equal(txt.includes("\u2014"), false, `${rel} must contain zero em dashes`);
    assert.equal(borderLeftRe.test(txt), false, `${rel} must contain zero border-left stripes`);
    assert.equal(britRegex.test(txt), false, `${rel} must use American English only`);
  }
});
