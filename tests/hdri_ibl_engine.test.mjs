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
  "ibl_garage_night.webp",
  "ibl_depot_sunrise.webp",
  "ibl_detroit_boardroom.webp",
  "ibl_factory_floor.webp"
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

test("All 4 360-degree photographic IBL WebP assets exist with valid RIFF/WEBP headers and total <= 450 KB", () => {
  const iblDir = path.join(ROOT, "assets", "ibl");
  assert.ok(fs.existsSync(iblDir), "assets/ibl directory must exist");

  let totalBytes = 0;
  for (const fname of IBL_FILES) {
    const full = path.join(iblDir, fname);
    assert.ok(fs.existsSync(full), `Missing IBL asset: ${fname}`);
    const buf = fs.readFileSync(full);
    totalBytes += buf.length;
    assert.ok(buf.length > 16 * 1024, `${fname} must be a real photographic panorama (> 16 KB)`);
    assert.equal(buf.subarray(0, 4).toString("ascii"), "RIFF", `${fname} must begin with RIFF header`);
    assert.equal(buf.subarray(8, 12).toString("ascii"), "WEBP", `${fname} must contain WEBP signature`);
  }

  assert.ok(
    totalBytes <= 450 * 1024,
    `Total IBL panorama size must stay <= 450 KB (got ${(totalBytes / 1024).toFixed(1)} KB)`
  );
});

test("expandSrgbPixelToHdrLinear keeps dark/mid pixels linear (<= 1.0) and expands bright light sources (>= 5.0 nits)", () => {
  assert.equal(typeof LOOKDEV.expandSrgbPixelToHdrLinear, "function");

  // Pure black stays zero
  const black = LOOKDEV.expandSrgbPixelToHdrLinear(0, 0, 0);
  assert.deepEqual(black, [0, 0, 0]);

  // Midtones below 0.78 stay physically accurate inverse-sRGB linear (<= 0.65)
  const mid = LOOKDEV.expandSrgbPixelToHdrLinear(0.5, 0.5, 0.5);
  const expectedMid = Math.pow(0.5, 2.2);
  assert.ok(Math.abs(mid[0] - expectedMid) < 1e-6, "Midtone 0.5 must follow pow(c, 2.2)");
  assert.ok(mid[0] <= 1.0 && mid[1] <= 1.0 && mid[2] <= 1.0, "Midtones must remain <= 1.0");

  // Boundary luminance 0.78 stays <= 0.65 nits with smooth C1 continuity
  const knee = LOOKDEV.expandSrgbPixelToHdrLinear(0.78, 0.78, 0.78);
  assert.ok(knee[0] > 0.50 && knee[0] <= 0.65, `Knee 0.78 must stay in diffuse linear range (got ${knee[0]})`);

  // Bright light source (0.98 white) expands cleanly to >= 5.0 HDR nits across every preset boost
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

  // Warm sunrise highlight preserves chromatic ratio (R > G > B)
  const sun = LOOKDEV.expandSrgbPixelToHdrLinear(1.0, 0.92, 0.76, 8.5);
  assert.ok(sun[0] > sun[1] && sun[1] > sun[2] && sun[0] > 2.5, "Warm light source must preserve color ratio during HDR boost");
});

test("loadPhotographicIBL builds HDR FloatType DataTexture, runs PMREM, cleans temporary GPU objects, and disposes cleanly", () => {
  const events = [];
  let createdDataTex = null;
  let lastImg = null;
  let lastCanvas = null;

  class MockImage {
    constructor() {
      this.width = 4;
      this.height = 2;
      this.naturalWidth = 4;
      this.naturalHeight = 2;
      lastImg = this;
    }
    set src(v) {
      this._src = v;
    }
    get src() {
      return this._src;
    }
  }

  // Top row (y=0 in canvas -> ceiling/lights) is bright white (250); bottom row (y=1 -> floor) is dark (51)
  const mockPixels = new Uint8ClampedArray(4 * 2 * 4);
  for (let x = 0; x < 4; x++) {
    const topIdx = x * 4;
    mockPixels[topIdx] = 250;
    mockPixels[topIdx + 1] = 250;
    mockPixels[topIdx + 2] = 250;
    mockPixels[topIdx + 3] = 255;

    const botIdx = (4 + x) * 4;
    mockPixels[botIdx] = 51;
    mockPixels[botIdx + 1] = 51;
    mockPixels[botIdx + 2] = 51;
    mockPixels[botIdx + 3] = 255;
  }

  const mockDocument = {
    createElement(tag) {
      assert.equal(tag, "canvas");
      const c = {
        width: 0,
        height: 0,
        getContext() {
          return {
            drawImage() { events.push("drawImage"); },
            getImageData() { return { data: mockPixels }; }
          };
        }
      };
      lastCanvas = c;
      return c;
    }
  };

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
        texture: { isTexture: true, name: "PMREM.photo" },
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

  globalThis.__epiphanyLookdev = { preset: "factory", photoIblLoaded: false, iblPreset: "factory" };

  const handle = LOOKDEV.loadPhotographicIBL({
    THREE: mockTHREE,
    renderer: mockRenderer,
    scene: mockScene,
    preset: "factory",
    Image: MockImage,
    document: mockDocument,
    onReady() { readyFired = true; }
  });

  assert.equal(lastImg.src, "assets/ibl/ibl_factory_floor.webp");
  assert.equal(handle.isLoaded(), false, "Must stay on synchronous fallback before async WebP onload");
  assert.equal(mockScene.environment, fallbackEnv, "Synchronous fallback remains active until image resolves");

  // Trigger image decode completion
  lastImg.onload();

  assert.equal(readyFired, true, "onReady callback must fire after PMREM generation");
  assert.equal(handle.isLoaded(), true, "Handle must report loaded after PMREM generation");
  assert.equal(mockScene.environment, handle.texture, "scene.environment must swap to photographic HDR PMREM texture");
  assert.equal(mockScene.userData.__photoIblTex, handle.texture, "scene.userData.__photoIblTex must track active HDRI");
  assert.equal(globalThis.__epiphanyLookdev.photoIblLoaded, true);
  assert.equal(globalThis.__epiphanyLookdev.iblPreset, "factory");

  // Verify HDR DataTexture properties and Y-flip orientation (y=0 floor is dark linear, y=1 ceiling is HDR > 5.0 nits)
  assert.equal(createdDataTex.type, mockTHREE.FloatType);
  assert.equal(createdDataTex.format, mockTHREE.RGBAFormat);
  assert.equal(createdDataTex.mapping, mockTHREE.EquirectangularReflectionMapping);
  assert.equal(createdDataTex.minFilter, mockTHREE.LinearFilter);
  assert.ok(createdDataTex.data[0] < 0.1, "Bottom row (floor, y=0) must be dark linear reflectance");
  const topRowPixel = createdDataTex.data[4 * 4];
  assert.ok(topRowPixel >= 5.0, `Top row (ceiling lights, y=h-1) must expand to >= 5.0 HDR nits (got ${topRowPixel})`);

  // Verify temporary GPU objects & canvas were immediately released
  assert.equal(lastCanvas.width, 0);
  assert.equal(lastCanvas.height, 0);
  assert.ok(events.includes("disposeDataTexture"), "Temporary DataTexture must be disposed immediately");
  assert.ok(events.includes("disposePMREM"), "Temporary PMREMGenerator must be disposed immediately");

  // Idempotent teardown restores previous environment and disposes envRT exactly once
  handle.dispose();
  handle.dispose();
  assert.equal(events.filter((e) => e === "disposeEnvRT").length, 1, "envRT must be disposed exactly once");
  assert.equal(mockScene.environment, fallbackEnv, "Teardown must restore prior scene.environment cleanly");
  assert.equal(mockScene.userData.__photoIblTex, undefined);
});

test("build.sh bundles dist/assets/ibl/*.webp, dist/ stays <= 24.0 MiB, and strict hygiene holds", () => {
  const buildSh = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");
  assert.ok(buildSh.includes("dist/assets/ibl"), "build.sh must copy assets/ibl/ into dist/assets/ibl/");

  const distDir = path.join(ROOT, "dist");
  assert.ok(fs.existsSync(distDir), "dist/ must be built");
  for (const fname of IBL_FILES) {
    const dest = path.join(distDir, "assets", "ibl", fname);
    assert.ok(fs.existsSync(dest), `dist/assets/ibl/${fname} must be bundled`);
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
