/*
 * Epiphany Unified 35mm DSLR Optics, Bokeh Depth-of-Field, SSAO & Lookdev Engine
 * Shared across Act 1 Garage, Act 2 Detroit Exterior/Boardroom, and Act 3+ Factory Floor.
 * Exposes window.EPIPHANY_LOOKDEV (browser) and module.exports (Node tests).
 */
(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.EPIPHANY_LOOKDEV = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  function resolvePbrShaders() {
    if (typeof globalThis !== "undefined" && globalThis.EPIPHANY_PBR_SHADERS) {
      return globalThis.EPIPHANY_PBR_SHADERS;
    }
    if (typeof window !== "undefined" && window.EPIPHANY_PBR_SHADERS) {
      return window.EPIPHANY_PBR_SHADERS;
    }
    if (typeof require === "function") {
      try {
        return require("./pbr_textures_shaders.js");
      } catch (_e) {
        return null;
      }
    }
    return null;
  }

  const PRESETS = Object.freeze({
    garage: Object.freeze({
      name: "garage",
      ssao: Object.freeze({
        enabled: true,
        strength: 0.62,
        radius: 0.24,
        bias: 0.012,
        maxDist: 10.5,
        // Tight contact term: darkens the line where small parts meet the bench, which the 0.24 m kernel misses
        contactRadius: 0.05,
        contactStrength: 0.9
      }),
      ssr: Object.freeze({
        enabled: true,
        strength: 0.16,
        maxSteps: 18,
        thickness: 0.10,
        maxDist: 9.5,
        maxRayDist: 3.2
      }),
      dof: Object.freeze({
        enabled: true,
        focusDistance: 1.02,
        apertureRange: 1.16,
        maxBlur: 0.92,
        maxRadiusPx: 5.5,
        nearScale: 0.55
      }),
      bloom: Object.freeze({
        enabled: true,
        strength: 0.10,
        radius: 0.34,
        threshold: 2.45,
        // One specular pixel (the valve housing under the bench lamp) may not flood its neighbors
        maxLuminance: 5.0
      }),
      grade: Object.freeze({
        exposure: 1.06,
        contrast: 0.20,
        saturation: 1.10,
        vignette: 0.07,
        chroma: 0.00055,
        grain: 0.03,
        warmth: 0.0,
        shadowTint: Object.freeze([1.01, 0.985, 0.945]),
        highlightTint: Object.freeze([1.03, 0.992, 0.94])
      })
    }),
    factory: Object.freeze({
      name: "factory",
      ssao: Object.freeze({
        enabled: true,
        strength: 0.66,
        radius: 0.56,
        bias: 0.024,
        maxDist: 44.0
      }),
      ssr: Object.freeze({
        enabled: true,
        strength: 0.28,
        maxSteps: 18,
        thickness: 0.26,
        maxDist: 38.0,
        maxRayDist: 9.5
      }),
      dof: Object.freeze({
        enabled: true,
        focusDistance: 6.2,
        apertureRange: 1.38,
        maxBlur: 0.86,
        maxRadiusPx: 4.8,
        nearScale: 0.45
      }),
      bloom: Object.freeze({
        enabled: true,
        strength: 0.10,
        radius: 0.34,
        threshold: 2.45
      }),
      grade: Object.freeze({
        exposure: 1.08,
        contrast: 0.19,
        saturation: 1.07,
        vignette: 0.07,
        chroma: 0.00055,
        grain: 0.03,
        warmth: 0.0,
        shadowTint: Object.freeze([1.00, 0.99, 0.965]),
        highlightTint: Object.freeze([1.025, 0.995, 0.96])
      })
    }),
    depot_lot: Object.freeze({
      name: "depot_lot",
      ssao: Object.freeze({
        enabled: true,
        strength: 0.58,
        radius: 0.48,
        bias: 0.022,
        maxDist: 36.0
      }),
      ssr: Object.freeze({
        enabled: true,
        strength: 0.22,
        maxSteps: 18,
        thickness: 0.24,
        maxDist: 32.0,
        maxRayDist: 8.5
      }),
      dof: Object.freeze({
        enabled: true,
        focusDistance: 3.4,
        apertureRange: 1.24,
        maxBlur: 0.88,
        maxRadiusPx: 5.0,
        nearScale: 0.50
      }),
      bloom: Object.freeze({
        enabled: true,
        strength: 0.09,
        radius: 0.34,
        threshold: 2.45
      }),
      grade: Object.freeze({
        exposure: 1.05,
        contrast: 0.19,
        saturation: 1.08,
        vignette: 0.07,
        chroma: 0.00055,
        grain: 0.03,
        warmth: 0.0,
        shadowTint: Object.freeze([1.00, 0.99, 0.96]),
        highlightTint: Object.freeze([1.03, 0.995, 0.95])
      })
    }),
    boardroom: Object.freeze({
      name: "boardroom",
      ssao: Object.freeze({
        enabled: true,
        strength: 0.60,
        radius: 0.34,
        bias: 0.016,
        maxDist: 22.0
      }),
      ssr: Object.freeze({
        enabled: true,
        strength: 0.24,
        maxSteps: 18,
        thickness: 0.14,
        maxDist: 18.0,
        maxRayDist: 4.5
      }),
      dof: Object.freeze({
        enabled: true,
        focusDistance: 2.5,
        apertureRange: 1.18,
        maxBlur: 0.92,
        maxRadiusPx: 5.4,
        nearScale: 0.52
      }),
      bloom: Object.freeze({
        enabled: true,
        strength: 0.06,
        radius: 0.32,
        threshold: 2.60
      }),
      grade: Object.freeze({
        exposure: 1.06,
        contrast: 0.20,
        saturation: 1.08,
        vignette: 0.07,
        chroma: 0.00055,
        grain: 0.03,
        warmth: 0.0,
        shadowTint: Object.freeze([1.01, 0.985, 0.95]),
        highlightTint: Object.freeze([1.03, 0.995, 0.95])
      })
    })
  });

  const IBL_HDR_THRESHOLD = 0.78;
  const IBL_HDR_EXPONENT = 2.4;
  const IBL_DEFAULT_HDR_BOOST = 7.5;
  const IBL_DEFAULT_MAX_RADIANCE = 64.0;

  const IBL_PRESETS = Object.freeze({
    garage: Object.freeze({
      preset: "garage",
      url: "assets/ibl/ibl_garage_night.hdr",
      format: "hdr",
      hdrBoost: 7.5,
      hdrExposure: 0.88,
      maxRadiance: 44.0,
      evRange: 17.6
    }),
    depot_lot: Object.freeze({
      preset: "depot_lot",
      url: "assets/ibl/ibl_depot_sunrise.hdr",
      format: "hdr",
      hdrBoost: 8.5,
      hdrExposure: 0.82,
      maxRadiance: 56.0,
      evRange: 16.2
    }),
    boardroom: Object.freeze({
      preset: "boardroom",
      url: "assets/ibl/ibl_detroit_boardroom.hdr",
      format: "hdr",
      hdrBoost: 6.5,
      hdrExposure: 0.68,
      maxRadiance: 34.0,
      evRange: 12.8
    }),
    factory: Object.freeze({
      preset: "factory",
      url: "assets/ibl/ibl_factory_floor.hdr",
      format: "hdr",
      hdrBoost: 9.0,
      hdrExposure: 0.28,
      maxRadiance: 28.0,
      evRange: 15.3
    })
  });

  function clamp(v, lo, hi) {
    return v < lo ? lo : (v > hi ? hi : v);
  }

  function parseRadianceHdr(buffer, opts) {
    const o = opts || {};
    let bytes;
    if (buffer instanceof Uint8Array) {
      bytes = buffer;
    } else if (ArrayBuffer.isView(buffer)) {
      bytes = new Uint8Array(buffer.buffer, buffer.byteOffset, buffer.byteLength);
    } else if (buffer instanceof ArrayBuffer) {
      bytes = new Uint8Array(buffer);
    } else {
      throw new Error("parseRadianceHdr expects an ArrayBuffer or TypedArray");
    }

    const len = bytes.length;
    if (len < 16) {
      throw new Error("Radiance HDR buffer is too small");
    }

    let pos = 0;
    function readLine() {
      if (pos >= len) return null;
      const start = pos;
      while (pos < len && bytes[pos] !== 0x0a) {
        pos++;
      }
      let end = pos;
      if (pos < len && bytes[pos] === 0x0a) {
        pos++;
      }
      if (end > start && bytes[end - 1] === 0x0d) {
        end--;
      }
      let s = "";
      for (let i = start; i < end; i++) {
        s += String.fromCharCode(bytes[i]);
      }
      return s;
    }

    const magic = readLine();
    if (!magic || (magic.indexOf("#?RADIANCE") !== 0 && magic.indexOf("#?RGBE") !== 0)) {
      throw new Error("Invalid Radiance HDR magic header: " + String(magic));
    }

    let headerExposure = 1.0;
    let formatStr = "";
    while (pos < len) {
      const line = readLine();
      if (line === null) {
        throw new Error("Unexpected EOF inside Radiance HDR header");
      }
      const trimmed = line.trim();
      if (trimmed.length === 0) {
        break;
      }
      if (trimmed.indexOf("EXPOSURE=") === 0) {
        const val = parseFloat(trimmed.slice(9).trim());
        if (isFinite(val) && val > 0) {
          headerExposure *= val;
        }
      } else if (trimmed.indexOf("FORMAT=") === 0) {
        formatStr = trimmed.slice(7).trim();
      }
    }

    if (formatStr && formatStr !== "32-bit_rle_rgbe") {
      throw new Error("Unsupported Radiance HDR format: " + formatStr);
    }

    const resLine = readLine();
    if (!resLine) {
      throw new Error("Missing Radiance HDR resolution line");
    }
    const resMatch = /^\s*([+-])Y\s+(\d+)\s+([+-])X\s+(\d+)\s*$/.exec(resLine);
    if (!resMatch) {
      throw new Error("Unsupported Radiance HDR resolution line: " + resLine);
    }
    const flipYAxis = resMatch[1] === "-";
    const flipXAxis = resMatch[3] === "-";
    const height = parseInt(resMatch[2], 10);
    const width = parseInt(resMatch[4], 10);
    if (!(width > 0 && height > 0 && width <= 16384 && height <= 16384)) {
      throw new Error("Invalid Radiance HDR dimensions: " + width + "x" + height);
    }

    const exposureScale = (typeof o.exposureScale === "number" && isFinite(o.exposureScale) && o.exposureScale > 0)
      ? o.exposureScale
      : 1.0;
    const maxRadiance = (typeof o.maxRadiance === "number" && isFinite(o.maxRadiance) && o.maxRadiance > 0)
      ? o.maxRadiance
      : IBL_DEFAULT_MAX_RADIANCE;
    const invHeaderExposure = exposureScale / headerExposure;

    const floatData = new Float32Array(width * height * 4);
    const scanline = new Uint8Array(width * 4);
    let rawPeakLum = 0.0;
    let clampedPeakLum = 0.0;
    let minNonZeroLum = Infinity;
    let sumLum = 0.0;

    for (let y = 0; y < height; y++) {
      if (pos + 4 > len) {
        throw new Error("Truncated Radiance HDR scanline at row " + y);
      }
      const b0 = bytes[pos];
      const b1 = bytes[pos + 1];
      const b2 = bytes[pos + 2];
      const b3 = bytes[pos + 3];

      const isNewRle = (width >= 8 && width <= 32767 && b0 === 2 && b1 === 2 && (b2 & 0x80) === 0 && (((b2 << 8) | b3) === width));
      if (isNewRle) {
        pos += 4;
        for (let ch = 0; ch < 4; ch++) {
          let x = 0;
          while (x < width) {
            if (pos >= len) {
              throw new Error("Truncated Radiance HDR RLE stream at row " + y);
            }
            const count = bytes[pos++];
            if (count > 128) {
              const runLen = count - 128;
              if (pos >= len || x + runLen > width) {
                throw new Error("Invalid Radiance HDR RLE run at row " + y);
              }
              const val = bytes[pos++];
              for (let k = 0; k < runLen; k++) {
                scanline[(x + k) * 4 + ch] = val;
              }
              x += runLen;
            } else {
              if (count === 0 || pos + count > len || x + count > width) {
                throw new Error("Invalid Radiance HDR RLE literal at row " + y);
              }
              for (let k = 0; k < count; k++) {
                scanline[(x + k) * 4 + ch] = bytes[pos++];
              }
              x += count;
            }
          }
        }
      } else {
        // Uncompressed or legacy RLE scanline
        let x = 0;
        let rleShift = 0;
        while (x < width) {
          if (pos + 4 > len) {
            throw new Error("Truncated uncompressed Radiance HDR scanline at row " + y);
          }
          const r = bytes[pos++];
          const g = bytes[pos++];
          const b = bytes[pos++];
          const e = bytes[pos++];
          if (r === 1 && g === 1 && b === 1 && x > 0) {
            const repeat = e << rleShift;
            rleShift += 8;
            const prevIdx = (x - 1) * 4;
            const pr = scanline[prevIdx];
            const pg = scanline[prevIdx + 1];
            const pb = scanline[prevIdx + 2];
            const pe = scanline[prevIdx + 3];
            for (let k = 0; k < repeat && x < width; k++, x++) {
              const idx = x * 4;
              scanline[idx] = pr;
              scanline[idx + 1] = pg;
              scanline[idx + 2] = pb;
              scanline[idx + 3] = pe;
            }
          } else {
            rleShift = 0;
            const idx = x * 4;
            scanline[idx] = r;
            scanline[idx + 1] = g;
            scanline[idx + 2] = b;
            scanline[idx + 3] = e;
            x++;
          }
        }
      }

      // WebGL DataTexture (flipY=false): row 0 is nadir (-Y), row height-1 is zenith (+Y)
      const dstY = flipYAxis ? (height - 1 - y) : y;
      const dstRowOffset = dstY * width * 4;

      for (let x = 0; x < width; x++) {
        const si = x * 4;
        const dstX = flipXAxis ? (width - 1 - x) : x;
        const di = dstRowOffset + dstX * 4;
        const expByte = scanline[si + 3];
        let fr = 0.0;
        let fg = 0.0;
        let fb = 0.0;
        if (expByte > 0) {
          const scale = Math.pow(2.0, expByte - 136) * invHeaderExposure;
          fr = (scanline[si] + 0.5) * scale;
          fg = (scanline[si + 1] + 0.5) * scale;
          fb = (scanline[si + 2] + 0.5) * scale;
          const rawLum = 0.2126 * fr + 0.7152 * fg + 0.0722 * fb;
          if (rawLum > rawPeakLum) rawPeakLum = rawLum;
          if (rawLum > 1e-4 && rawLum < minNonZeroLum) minNonZeroLum = rawLum;

          // Chromaticity-preserving radiance clamp prevents firefly bloom spikes
          const peakCh = fr > fg ? (fr > fb ? fr : fb) : (fg > fb ? fg : fb);
          if (peakCh > maxRadiance) {
            const k = maxRadiance / peakCh;
            fr *= k;
            fg *= k;
            fb *= k;
          }
          const clampedLum = 0.2126 * fr + 0.7152 * fg + 0.0722 * fb;
          if (clampedLum > clampedPeakLum) clampedPeakLum = clampedLum;
          sumLum += clampedLum;
        }
        floatData[di] = fr;
        floatData[di + 1] = fg;
        floatData[di + 2] = fb;
        floatData[di + 3] = 1.0;
      }
    }

    const totalPx = width * height;
    const meanLum = totalPx > 0 ? (sumLum / totalPx) : 0.0;
    const evRange = (rawPeakLum > 0 && isFinite(minNonZeroLum) && minNonZeroLum > 0)
      ? Math.log2(rawPeakLum / minNonZeroLum)
      : 0.0;

    return {
      width: width,
      height: height,
      data: floatData,
      exposure: headerExposure,
      rawPeakLuminance: rawPeakLum,
      peakLuminance: clampedPeakLum,
      meanLuminance: meanLum,
      evRange: evRange
    };
  }

  function expandSrgbPixelToHdrLinear(r, g, b, hdrBoost) {
    const sr = clamp(Number(r) || 0, 0.0, 1.0);
    const sg = clamp(Number(g) || 0, 0.0, 1.0);
    const sb = clamp(Number(b) || 0, 0.0, 1.0);
    const boost = typeof hdrBoost === "number" && isFinite(hdrBoost)
      ? Math.max(0.0, hdrBoost)
      : IBL_DEFAULT_HDR_BOOST;
    const lum = 0.2126 * sr + 0.7152 * sg + 0.0722 * sb;
    let gain = 1.0;
    if (lum > IBL_HDR_THRESHOLD) {
      const t = (lum - IBL_HDR_THRESHOLD) / (1.0 - IBL_HDR_THRESHOLD);
      gain = 1.0 + boost * Math.pow(t, IBL_HDR_EXPONENT);
    }
    return [
      Math.pow(sr, 2.2) * gain,
      Math.pow(sg, 2.2) * gain,
      Math.pow(sb, 2.2) * gain
    ];
  }

  function getIblPreset(name) {
    if (typeof name === "string" && IBL_PRESETS[name]) {
      return IBL_PRESETS[name];
    }
    return IBL_PRESETS.garage;
  }

  function getRendererColorSpace(renderer) {
    if (!renderer) return null;
    if ("outputColorSpace" in renderer) return renderer.outputColorSpace;
    return renderer.outputEncoding;
  }

  function setRendererColorSpace(renderer, value) {
    if (!renderer || value === undefined || value === null) return;
    if ("outputColorSpace" in renderer) {
      renderer.outputColorSpace = value;
    } else {
      renderer.outputEncoding = value;
    }
  }

  function setTextureLinearColorSpace(THREE, tex) {
    if (!tex) return;
    if (THREE && typeof THREE.LinearSRGBColorSpace !== "undefined") {
      tex.colorSpace = THREE.LinearSRGBColorSpace;
    } else if (THREE && typeof THREE.LinearEncoding !== "undefined") {
      tex.encoding = THREE.LinearEncoding;
    }
  }

  function buildProceduralFallbackPMREM(THREE, renderer) {
    if (!THREE || !renderer || !THREE.PMREMGenerator || !THREE.Scene || !THREE.Color) return null;
    const prevTarget = renderer.getRenderTarget ? renderer.getRenderTarget() : null;
    const prevToneMapping = renderer.toneMapping;
    const prevColorSpace = getRendererColorSpace(renderer);
    const prevAutoClear = renderer.autoClear;
    const envScene = new THREE.Scene();
    envScene.background = new THREE.Color("#14171c");
    const pmremGen = new THREE.PMREMGenerator(renderer);
    const rt = pmremGen.fromScene(envScene, 0.04);
    pmremGen.dispose();
    if (renderer.setRenderTarget) renderer.setRenderTarget(prevTarget);
    renderer.toneMapping = prevToneMapping;
    setRendererColorSpace(renderer, prevColorSpace);
    renderer.autoClear = prevAutoClear;
    return rt;
  }

  function loadPhotographicIBL(opts) {
    const o = opts || {};
    const THREE = o.THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    const renderer = o.renderer || null;
    const scene = o.scene || null;
    const iblCfg = getIblPreset(o.preset);
    const presetName = iblCfg.preset;
    const assetUrl = typeof o.url === "string" && o.url.length > 0 ? o.url : iblCfg.url;
    const boost = typeof o.hdrBoost === "number" && isFinite(o.hdrBoost)
      ? Math.max(0.0, o.hdrBoost)
      : iblCfg.hdrBoost;
    const hdrExposure = typeof o.hdrExposure === "number" && isFinite(o.hdrExposure) && o.hdrExposure > 0
      ? o.hdrExposure
      : (typeof iblCfg.hdrExposure === "number" ? iblCfg.hdrExposure : 1.0);
    const maxRadiance = typeof o.maxRadiance === "number" && isFinite(o.maxRadiance) && o.maxRadiance > 0
      ? o.maxRadiance
      : (typeof iblCfg.maxRadiance === "number" ? iblCfg.maxRadiance : IBL_DEFAULT_MAX_RADIANCE);
    const isHdrAsset = o.format === "hdr" || /\.hdr(\?.*)?$/i.test(assetUrl);

    let envRT = null;
    let fallbackRT = null;
    let disposed = false;
    let loaded = false;
    let trueHdrIbl = false;
    let iblEvRange = isHdrAsset && typeof iblCfg.evRange === "number" ? iblCfg.evRange : 0.0;
    let peakLuminance = 0.0;
    let activeImg = null;
    let abortCtrl = null;
    const prevEnv = scene ? scene.environment : null;

    function dispose() {
      if (disposed) return;
      disposed = true;
      if (abortCtrl && typeof abortCtrl.abort === "function") {
        try { abortCtrl.abort(); } catch (e) {}
        abortCtrl = null;
      }
      if (activeImg) {
        activeImg.onload = null;
        activeImg.onerror = null;
        activeImg = null;
      }
      if (fallbackRT) {
        if (scene && scene.environment === fallbackRT.texture) {
          scene.environment = prevEnv || null;
        }
        fallbackRT.dispose();
        fallbackRT = null;
      }
      if (envRT) {
        if (scene && scene.environment === envRT.texture) {
          scene.environment = prevEnv || null;
        }
        if (scene && scene.userData && scene.userData.__photoIblTex === envRT.texture) {
          delete scene.userData.__photoIblTex;
          delete scene.userData.__photoIblPreset;
          delete scene.userData.__trueHdrIbl;
          delete scene.userData.__iblEvRange;
        }
        envRT.dispose();
        envRT = null;
      }
      loaded = false;
    }

    const handle = {
      preset: presetName,
      url: assetUrl,
      hdrBoost: boost,
      hdrExposure: hdrExposure,
      maxRadiance: maxRadiance,
      get envRT() { return envRT; },
      get texture() { return envRT ? envRT.texture : null; },
      get loaded() { return loaded; },
      get trueHdrIbl() { return trueHdrIbl; },
      get iblEvRange() { return iblEvRange; },
      get peakLuminance() { return peakLuminance; },
      isLoaded: function () { return loaded && !disposed && !!envRT; },
      dispose: dispose
    };

    if (!THREE || !renderer || !scene || !THREE.DataTexture || !THREE.PMREMGenerator) {
      return handle;
    }

    function commitFloatEquirectToPMREM(floatArray, w, h, isTrueHdr, evStops, peakLum) {
      if (disposed) return;
      let hdrTex = null;
      let pmremGen = null;
      try {
        hdrTex = new THREE.DataTexture(floatArray, w, h, THREE.RGBAFormat, THREE.FloatType);
        hdrTex.mapping = THREE.EquirectangularReflectionMapping;
        const hasFloatLinear = !!(
          renderer.extensions &&
          typeof renderer.extensions.get === "function" &&
          renderer.extensions.get("OES_texture_float_linear")
        );
        hdrTex.minFilter = hasFloatLinear ? THREE.LinearFilter : THREE.NearestFilter;
        hdrTex.magFilter = hasFloatLinear ? THREE.LinearFilter : THREE.NearestFilter;
        setTextureLinearColorSpace(THREE, hdrTex);
        hdrTex.generateMipmaps = false;
        hdrTex.flipY = false;
        hdrTex.needsUpdate = true;

        const prevTarget = renderer.getRenderTarget ? renderer.getRenderTarget() : null;
        const prevToneMapping = renderer.toneMapping;
        const prevColorSpace = getRendererColorSpace(renderer);
        const prevAutoClear = renderer.autoClear;

        pmremGen = new THREE.PMREMGenerator(renderer);
        if (typeof pmremGen.compileEquirectangularShader === "function") {
          pmremGen.compileEquirectangularShader();
        }
        const nextEnvRT = pmremGen.fromEquirectangular(hdrTex);

        hdrTex.dispose();
        hdrTex = null;
        pmremGen.dispose();
        pmremGen = null;

        if (renderer.setRenderTarget) renderer.setRenderTarget(prevTarget);
        renderer.toneMapping = prevToneMapping;
        setRendererColorSpace(renderer, prevColorSpace);
        renderer.autoClear = prevAutoClear;

        if (disposed) {
          nextEnvRT.dispose();
          return;
        }

        if (fallbackRT) {
          fallbackRT.dispose();
          fallbackRT = null;
        }
        envRT = nextEnvRT;
        loaded = true;
        trueHdrIbl = !!isTrueHdr;
        iblEvRange = Number((evStops || 0).toFixed(1));
        peakLuminance = Number((peakLum || 0).toFixed(2));

        if (!scene.userData) scene.userData = {};
        scene.userData.__photoIblTex = envRT.texture;
        scene.userData.__photoIblPreset = presetName;
        scene.userData.__trueHdrIbl = trueHdrIbl;
        scene.userData.__iblEvRange = iblEvRange;
        scene.environment = envRT.texture;

        if (typeof globalThis !== "undefined") {
          if (!globalThis.__epiphanyLookdev) {
            globalThis.__epiphanyLookdev = {
              preset: presetName,
              photoIblLoaded: true,
              trueHdrIbl: trueHdrIbl,
              iblEvRange: iblEvRange,
              iblPreset: presetName
            };
          } else if (!globalThis.__epiphanyLookdev.preset || globalThis.__epiphanyLookdev.preset === presetName) {
            globalThis.__epiphanyLookdev.photoIblLoaded = true;
            globalThis.__epiphanyLookdev.trueHdrIbl = trueHdrIbl;
            globalThis.__epiphanyLookdev.iblEvRange = iblEvRange;
            globalThis.__epiphanyLookdev.iblPreset = presetName;
          }
        }

        if (typeof o.onReady === "function") {
          o.onReady(handle);
        }
      } catch (err) {
        if (hdrTex && typeof hdrTex.dispose === "function") hdrTex.dispose();
        if (pmremGen && typeof pmremGen.dispose === "function") pmremGen.dispose();
        if (typeof o.onError === "function") {
          o.onError(err);
        }
      }
    }

    if (isHdrAsset) {
      const fetchFn = o.fetch || (typeof fetch === "function" ? fetch : null);
      if (!fetchFn) {
        return handle;
      }

      // Synchronous procedural fallback only when scene has no prior environment map
      if (!scene.environment) {
        fallbackRT = buildProceduralFallbackPMREM(THREE, renderer);
        if (fallbackRT) {
          scene.environment = fallbackRT.texture;
        }
      }

      const fetchOpts = {};
      if (typeof AbortController === "function") {
        abortCtrl = new AbortController();
        fetchOpts.signal = abortCtrl.signal;
      }

      Promise.resolve()
        .then(function () {
          return fetchFn(assetUrl, fetchOpts);
        })
        .then(function (resp) {
          if (disposed) return null;
          if (!resp || (resp.ok === false)) {
            throw new Error("Failed to fetch Radiance HDR IBL (" + assetUrl + "): HTTP " + (resp ? resp.status : "error"));
          }
          return resp.arrayBuffer();
        })
        .then(function (buf) {
          abortCtrl = null;
          if (disposed || !buf) return;
          const parsed = parseRadianceHdr(buf, {
            exposureScale: hdrExposure,
            maxRadiance: maxRadiance
          });
          commitFloatEquirectToPMREM(
            parsed.data,
            parsed.width,
            parsed.height,
            true,
            parsed.evRange,
            parsed.peakLuminance
          );
        })
        .catch(function (err) {
          abortCtrl = null;
          if (!disposed && typeof o.onError === "function") {
            o.onError(err);
          }
        });

      return handle;
    }

    const ImageCtor = o.Image || (typeof Image !== "undefined" ? Image : null);
    const doc = o.document || (typeof document !== "undefined" ? document : null);
    if (!ImageCtor || !doc || typeof doc.createElement !== "function") {
      return handle;
    }

    // Synchronous procedural fallback only when scene has no prior environment map
    if (!scene.environment) {
      fallbackRT = buildProceduralFallbackPMREM(THREE, renderer);
      if (fallbackRT) {
        scene.environment = fallbackRT.texture;
      }
    }

    const img = new ImageCtor();
    activeImg = img;
    img.crossOrigin = "anonymous";
    if ("decoding" in img) {
      img.decoding = "async";
    }
    img.onload = function () {
      activeImg = null;
      if (disposed) return;
      try {
        const w = img.naturalWidth || img.width || 1024;
        const h = img.naturalHeight || img.height || 512;
        const canvas = doc.createElement("canvas");
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext("2d", { willReadFrequently: true });
        if (!ctx) throw new Error("2D canvas context unavailable for photographic IBL");
        ctx.drawImage(img, 0, 0, w, h);
        const pixels = ctx.getImageData(0, 0, w, h).data;
        canvas.width = 0;
        canvas.height = 0;

        const floatArray = new Float32Array(w * h * 4);
        const inv255 = 1.0 / 255.0;
        const invKnee = 1.0 / (1.0 - IBL_HDR_THRESHOLD);
        let maxLum = 0.0;
        for (let y = 0; y < h; y++) {
          const srcRow = (h - 1 - y) * w * 4;
          const dstRow = y * w * 4;
          for (let x = 0; x < w; x++) {
            const si = srcRow + x * 4;
            const di = dstRow + x * 4;
            const sr = pixels[si] * inv255;
            const sg = pixels[si + 1] * inv255;
            const sb = pixels[si + 2] * inv255;
            const lum = 0.2126 * sr + 0.7152 * sg + 0.0722 * sb;
            let gain = 1.0;
            if (lum > IBL_HDR_THRESHOLD) {
              const t = (lum - IBL_HDR_THRESHOLD) * invKnee;
              gain = 1.0 + boost * Math.pow(t, IBL_HDR_EXPONENT);
            }
            const lr = Math.pow(sr, 2.2) * gain;
            const lg = Math.pow(sg, 2.2) * gain;
            const lb = Math.pow(sb, 2.2) * gain;
            const lLum = 0.2126 * lr + 0.7152 * lg + 0.0722 * lb;
            if (lLum > maxLum) maxLum = lLum;
            floatArray[di] = lr;
            floatArray[di + 1] = lg;
            floatArray[di + 2] = lb;
            floatArray[di + 3] = 1.0;
          }
        }

        commitFloatEquirectToPMREM(floatArray, w, h, false, 8.0, maxLum);
      } catch (err) {
        if (typeof o.onError === "function") {
          o.onError(err);
        }
      }
    };
    img.onerror = function (err) {
      activeImg = null;
      if (!disposed && typeof o.onError === "function") {
        o.onError(err);
      }
    };
    img.src = assetUrl;

    return handle;
  }

  function linearizeDepth(depthSample, cameraNear, cameraFar) {
    const d = clamp(Number(depthSample), 0.0, 1.0);
    const n = Math.max(1e-4, Number(cameraNear) || 0.05);
    const f = Math.max(n + 1e-3, Number(cameraFar) || 50.0);
    const zNdc = d * 2.0 - 1.0;
    return (2.0 * n * f) / (f + n - zNdc * (f - n));
  }

  function computeCircleOfConfusion(linearZ, focusDist, apertureRange, maxBlur, nearScale) {
    const z = Math.max(0.01, Number(linearZ) || 0.01);
    const focus = Math.max(0.05, Number(focusDist) || 1.0);
    const range = Math.max(0.05, Number(apertureRange) || 1.2);
    const limit = clamp(typeof maxBlur === "number" ? maxBlur : 1.0, 0.0, 1.0);
    const fgScale = typeof nearScale === "number" ? clamp(nearScale, 0.1, 1.5) : 1.0;
    let raw = Math.abs(z - focus) / (z * range);
    if (z < focus) {
      raw *= fgScale;
    }
    return clamp(raw, 0.0, limit);
  }

  function getPreset(name) {
    if (typeof name === "string" && PRESETS[name]) {
      return PRESETS[name];
    }
    return PRESETS.garage;
  }

  const PCSS_MARKER = "/* EPIPHANY_PCSS_R8 */";

  function installPcssContactShadows(THREE) {
    const T = THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    if (!T || !T.ShaderChunk || typeof T.ShaderChunk.shadowmap_pars_fragment !== "string") {
      return false;
    }
    const chunk = T.ShaderChunk.shadowmap_pars_fragment;
    if (T.ShaderChunk.__epiphanyPcssInstalled || chunk.indexOf(PCSS_MARKER) !== -1) {
      T.ShaderChunk.__epiphanyPcssInstalled = true;
      return true;
    }

    // Path A: Three.js r187 hardware sampler2DShadow PCF branch (upgrade 5-tap Vogel disk to adaptive 4+12 contact-hardening PCSS kernel)
    const r187Sig = "float getShadow( sampler2DShadow shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {";
    const r187AnchorIdx = chunk.indexOf(r187Sig);
    const vsmTag = "#elif defined( SHADOWMAP_TYPE_VSM )";
    const r187EndIdx = r187AnchorIdx !== -1 ? chunk.indexOf(vsmTag, r187AnchorIdx) : -1;
    if (r187AnchorIdx !== -1 && r187EndIdx !== -1) {
      const r187Block = [
        PCSS_MARKER,
        // Per-pixel disk rotation from a white-noise hash. Interleaved gradient noise (the earlier choice) only
        // looks random once TAA averages it over frames; held still it reads as a diagonal weave in wide penumbrae
        // such as the car's curved panels. White noise reads as the fine grain the grade already adds.
        "\t\tfloat epiphanyPcssNoise( vec2 p ) {",
        "\t\t\tvec3 p3 = fract( vec3( p.xyx ) * 0.1031 );",
        "\t\t\tp3 += dot( p3, p3.yzx + 33.33 );",
        "\t\t\treturn fract( ( p3.x + p3.y ) * p3.z );",
        "\t\t}",
        "\t\tfloat getShadow( sampler2DShadow shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {",
        "\t\t\tfloat shadow = 1.0;",
        "\t\t\tshadowCoord.xyz /= shadowCoord.w;",
        "\t\t\t#ifdef USE_REVERSED_DEPTH_BUFFER",
        "\t\t\t\tshadowCoord.z -= shadowBias;",
        "\t\t\t#else",
        "\t\t\t\tshadowCoord.z += shadowBias;",
        "\t\t\t#endif",
        "\t\t\tbool inFrustum = shadowCoord.x >= 0.0 && shadowCoord.x <= 1.0 && shadowCoord.y >= 0.0 && shadowCoord.y <= 1.0;",
        "\t\t\tbool frustumTest = inFrustum && shadowCoord.z <= 1.0;",
        "\t\t\tif ( frustumTest ) {",
        "\t\t\t\tvec2 texelSize = vec2( 1.0 ) / shadowMapSize;",
        "\t\t\t\tfloat rotAngle = epiphanyPcssNoise( gl_FragCoord.xy ) * 6.2831853;",
        "\t\t\t\tfloat radiusScale = clamp( shadowRadius, 1.0, 3.5 );",
        "\t\t\t\tvec2 probeRadius = texelSize * min( 5.5, 2.0 + radiusScale * 1.25 );",
        "\t\t\t\tfloat probeSum = 0.0;",
        "\t\t\t\tfor ( int i = 0; i < 4; i++ ) {",
        "\t\t\t\t\tvec2 bUv = clamp( shadowCoord.xy + vogelDiskSample( i, 4, rotAngle ) * probeRadius, vec2( 0.0005 ), vec2( 0.9995 ) );",
        "\t\t\t\t\tprobeSum += texture( shadowMap, vec3( bUv, shadowCoord.z ) );",
        "\t\t\t\t}",
        "\t\t\t\tfloat avgBlockerDepth = probeSum * 0.25;",
        "\t\t\t\tif ( avgBlockerDepth <= 0.004 || avgBlockerDepth >= 0.996 ) {",
        "\t\t\t\t\tshadow = avgBlockerDepth;",
        "\t\t\t\t} else {",
        "\t\t\t\t\tfloat penumbraRatio = smoothstep( 0.04, 0.92, 1.0 - abs( avgBlockerDepth * 2.0 - 1.0 ) );",
        "\t\t\t\t\tvec2 filterRadiusUv = texelSize * mix( 0.78, min( 5.8, 2.0 + radiusScale * 1.35 ), penumbraRatio );",
        "\t\t\t\t\tfloat pcfSum = probeSum;",
        "\t\t\t\t\tfor ( int j = 0; j < 6; j++ ) {",
        "\t\t\t\t\t\tvec2 pUv = clamp( shadowCoord.xy + vogelDiskSample( j, 6, rotAngle + 1.04719755 ) * filterRadiusUv, vec2( 0.0005 ), vec2( 0.9995 ) );",
        "\t\t\t\t\t\tpcfSum += texture( shadowMap, vec3( pUv, shadowCoord.z ) );",
        "\t\t\t\t\t}",
        "\t\t\t\t\tshadow = pcfSum * 0.1;",
        "\t\t\t\t}",
        "\t\t\t}",
        "\t\t\treturn mix( 1.0, shadow, shadowIntensity );",
        "\t\t}",
        "\t"
      ].join("\n");

      T.ShaderChunk.shadowmap_pars_fragment = chunk.slice(0, r187AnchorIdx) + r187Block + chunk.slice(r187EndIdx);
      T.ShaderChunk.__epiphanyPcssInstalled = true;
      return true;
    }

    // Path B: Legacy Three.js r147 SHADOWMAP_TYPE_PCF_SOFT fallback
    const startTag = "#elif defined( SHADOWMAP_TYPE_PCF_SOFT )";
    const endTag = "#elif defined( SHADOWMAP_TYPE_VSM )";
    const startIdx = chunk.indexOf(startTag);
    const endIdx = startIdx !== -1 ? chunk.indexOf(endTag, startIdx) : -1;
    if (startIdx === -1 || endIdx === -1) {
      return false;
    }

    const getShadowAnchor = "float getShadow(";
    const anchorIdx = chunk.indexOf(getShadowAnchor);
    if (anchorIdx === -1 || anchorIdx > startIdx) {
      return false;
    }

    const helperGlsl = [
      PCSS_MARKER,
      "\tfloat epiphanyPcssNoise( vec2 p ) {",
      "\t\tvec3 p3 = fract( vec3( p.xyx ) * 0.1031 );",
      "\t\tp3 += dot( p3, p3.yzx + 33.33 );",
      "\t\treturn fract( ( p3.x + p3.y ) * p3.z );",
      "\t}",
      "\t"
    ].join("\n");

    const pcssBlock = [
      "#elif defined( SHADOWMAP_TYPE_PCF_SOFT )",
      "\t\t\t" + PCSS_MARKER,
      "\t\t\tvec2 texelSize = vec2( 1.0 ) / shadowMapSize;",
      "\t\t\tfloat rotAngle = epiphanyPcssNoise( gl_FragCoord.xy ) * 6.2831853;",
      "\t\t\tfloat radiusScale = clamp( shadowRadius, 1.0, 3.5 );",
      "\t\t\tvec2 searchRadiusUv = texelSize * ( 4.2 + radiusScale * 2.1 );",
      "\t\t\tfloat blockerSum = 0.0;",
      "\t\t\tfloat numBlockers = 0.0;",
      "\t\t\tfloat centerBlockerD = unpackRGBAToDepth( texture2D( shadowMap, clamp( shadowCoord.xy, vec2( 0.0005 ), vec2( 0.9995 ) ) ) );",
      "\t\t\tif ( centerBlockerD < shadowCoord.z ) {",
      "\t\t\t\tblockerSum += centerBlockerD;",
      "\t\t\t\tnumBlockers += 1.0;",
      "\t\t\t}",
      "\t\t\tfor ( int i = 0; i < 8; i++ ) {",
      "\t\t\t\tfloat fi = float( i );",
      "\t\t\t\tfloat r = sqrt( ( fi + 0.5 ) / 8.0 );",
      "\t\t\t\tfloat theta = fi * 2.39996323 + rotAngle;",
      "\t\t\t\tvec2 bUv = clamp( shadowCoord.xy + vec2( cos( theta ), sin( theta ) ) * ( r * searchRadiusUv ), vec2( 0.0005 ), vec2( 0.9995 ) );",
      "\t\t\t\tfloat sampleDepth = unpackRGBAToDepth( texture2D( shadowMap, bUv ) );",
      "\t\t\t\tif ( sampleDepth < shadowCoord.z ) {",
      "\t\t\t\t\tblockerSum += sampleDepth;",
      "\t\t\t\t\tnumBlockers += 1.0;",
      "\t\t\t\t}",
      "\t\t\t}",
      "\t\t\tif ( numBlockers < 0.5 ) {",
      "\t\t\t\tshadow = 1.0;",
      "\t\t\t} else {",
      "\t\t\t\tfloat avgBlockerDepth = blockerSum / numBlockers;",
      "\t\t\t\tfloat receiverDelta = max( 0.0, shadowCoord.z - avgBlockerDepth );",
      "\t\t\t\tfloat penumbraRatio = smoothstep( 0.0015, 0.036, receiverDelta );",
      "\t\t\t\tfloat minFilterTexels = 0.68;",
      "\t\t\t\tfloat maxFilterTexels = min( 8.5, 3.6 + radiusScale * 1.9 );",
      "\t\t\t\tvec2 filterRadiusUv = texelSize * mix( minFilterTexels, maxFilterTexels, penumbraRatio );",
      "\t\t\t\tfloat pcfSum = 0.0;",
      "\t\t\t\tfor ( int j = 0; j < 12; j++ ) {",
      "\t\t\t\t\tfloat fj = float( j );",
      "\t\t\t\t\tfloat r2 = sqrt( ( fj + 0.5 ) / 12.0 );",
      "\t\t\t\t\tfloat theta2 = fj * 2.39996323 + rotAngle + 1.04719755;",
      "\t\t\t\t\tvec2 pUv = clamp( shadowCoord.xy + vec2( cos( theta2 ), sin( theta2 ) ) * ( r2 * filterRadiusUv ), vec2( 0.0005 ), vec2( 0.9995 ) );",
      "\t\t\t\t\tpcfSum += texture2DCompare( shadowMap, pUv, shadowCoord.z );",
      "\t\t\t\t}",
      "\t\t\t\tshadow = pcfSum * ( 1.0 / 12.0 );",
      "\t\t\t}",
      "\t\t"
    ].join("\n");

    const patched =
      chunk.slice(0, anchorIdx) +
      helperGlsl +
      chunk.slice(anchorIdx, startIdx) +
      pcssBlock +
      chunk.slice(endIdx);

    T.ShaderChunk.shadowmap_pars_fragment = patched;
    T.ShaderChunk.__epiphanyPcssInstalled = true;
    return true;
  }

  function applyCleanShadowBias(light, size, opts) {
    const o = opts || {};
    installPcssContactShadows(o.THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null));
    if (!light || !light.shadow) return light;
    const mapDim = typeof size === "number" && size > 0 ? Math.round(size) : 2048;
    light.castShadow = true;
    if (light.shadow.mapSize && light.shadow.mapSize.set) {
      light.shadow.mapSize.set(mapDim, mapDim);
    }
    light.shadow.bias = typeof o.bias === "number" ? o.bias : -0.00035;
    light.shadow.normalBias = typeof o.normalBias === "number" ? o.normalBias : 0.024;
    if (typeof o.radius === "number") {
      light.shadow.radius = o.radius;
    }
    const cam = light.shadow.camera;
    if (cam) {
      if (typeof o.near === "number") cam.near = o.near;
      if (typeof o.far === "number") cam.far = o.far;
      if (typeof o.left === "number") cam.left = o.left;
      if (typeof o.right === "number") cam.right = o.right;
      if (typeof o.top === "number") cam.top = o.top;
      if (typeof o.bottom === "number") cam.bottom = o.bottom;
      if (cam.updateProjectionMatrix) cam.updateProjectionMatrix();
    }
    return light;
  }

  const PBR_MAP_KEYS = [
    "map",
    "normalMap",
    "roughnessMap",
    "metalnessMap",
    "aoMap",
    "bumpMap",
    "emissiveMap",
    "alphaMap"
  ];

  function applyMaxAnisotropy(rootObj, renderer) {
    if (!rootObj) return 1;
    if (renderer && renderer.__epiphanyActivePbrRig && typeof renderer.__epiphanyActivePbrRig.enrichRoot === "function") {
      renderer.__epiphanyActivePbrRig.enrichRoot(rootObj);
    } else if (rootObj.userData && rootObj.userData.__epiphanyPbrRig && typeof rootObj.userData.__epiphanyPbrRig.enrichRoot === "function") {
      rootObj.userData.__epiphanyPbrRig.enrichRoot(rootObj);
    }
    const AA = (typeof globalThis !== "undefined" && globalThis.EPIPHANY_AA) ? globalThis.EPIPHANY_AA : null;
    if (AA && typeof AA.auditSceneTextures === "function") {
      const T = typeof globalThis !== "undefined" ? globalThis.THREE : null;
      return AA.auditSceneTextures(rootObj, renderer, T).maxAnisotropy;
    }
    let maxAniso = 8;
    if (renderer && renderer.capabilities && typeof renderer.capabilities.getMaxAnisotropy === "function") {
      maxAniso = Math.min(16, Math.max(1, renderer.capabilities.getMaxAnisotropy()));
    }
    const applyMat = function (mat) {
      if (!mat) return;
      for (let i = 0; i < PBR_MAP_KEYS.length; i++) {
        const tex = mat[PBR_MAP_KEYS[i]];
        if (tex && typeof tex === "object") {
          tex.anisotropy = maxAniso;
          tex.needsUpdate = true;
        }
      }
    };
    if (typeof rootObj.traverse === "function") {
      rootObj.traverse(function (node) {
        if (!node || !node.material) return;
        if (Array.isArray(node.material)) {
          for (let i = 0; i < node.material.length; i++) applyMat(node.material[i]);
        } else {
          applyMat(node.material);
        }
      });
    } else if (rootObj.isMaterial || rootObj.map || rootObj.normalMap) {
      applyMat(rootObj);
    } else if (rootObj.isTexture) {
      rootObj.anisotropy = maxAniso;
      rootObj.needsUpdate = true;
    }
    return maxAniso;
  }

  function isNonDepthOccluder(obj) {
    if (!obj || !obj.isMesh || !obj.material) return false;
    const mat = obj.material;
    if (Array.isArray(mat)) {
      for (let i = 0; i < mat.length; i++) {
        const m = mat[i];
        if (!m) continue;
        if (m.transmission > 0) continue;
        if (m.depthWrite === false || (m.transparent === true && m.opacity < 0.82)) {
          return true;
        }
      }
      return false;
    }
    if (mat.transmission > 0) return false;
    return mat.depthWrite === false || (mat.transparent === true && mat.opacity < 0.82);
  }

  function upgradeStandardToPhysical(THREE, src, extra) {
    if (!THREE || !src || !THREE.MeshPhysicalMaterial) return src;
    const ex = extra || {};
    if (src.isMeshPhysicalMaterial) {
      if (typeof ex.transmission === "number") src.transmission = ex.transmission;
      if (typeof ex.thickness === "number") src.thickness = ex.thickness;
      if (typeof ex.ior === "number") src.ior = ex.ior;
      if (ex.attenuationColor !== undefined) {
        src.attenuationColor = ex.attenuationColor.isColor ? ex.attenuationColor.clone() : new THREE.Color(ex.attenuationColor);
      }
      if (typeof ex.attenuationDistance === "number") src.attenuationDistance = ex.attenuationDistance;
      if (typeof ex.sheen === "number") src.sheen = ex.sheen;
      if (typeof ex.sheenRoughness === "number") src.sheenRoughness = ex.sheenRoughness;
      if (ex.sheenColor !== undefined) {
        src.sheenColor = ex.sheenColor.isColor ? ex.sheenColor.clone() : new THREE.Color(ex.sheenColor);
      }
      if (typeof ex.clearcoat === "number") src.clearcoat = ex.clearcoat;
      if (typeof ex.clearcoatRoughness === "number") src.clearcoatRoughness = ex.clearcoatRoughness;
      if (typeof ex.specularIntensity === "number") src.specularIntensity = ex.specularIntensity;
      if (typeof ex.reflectivity === "number") src.reflectivity = ex.reflectivity;
      if (typeof ex.envMapIntensity === "number") src.envMapIntensity = ex.envMapIntensity;
      if (typeof ex.roughness === "number") src.roughness = ex.roughness;
      if (typeof ex.metalness === "number") src.metalness = ex.metalness;
      if (typeof ex.transparent === "boolean") src.transparent = ex.transparent;
      if (typeof ex.opacity === "number") src.opacity = ex.opacity;
      if (typeof ex.depthWrite === "boolean") src.depthWrite = ex.depthWrite;
      if (typeof ex.alphaToCoverage === "boolean") src.alphaToCoverage = ex.alphaToCoverage;
      src.needsUpdate = true;
      return src;
    }
    const params = {
      name: src.name,
      color: src.color ? src.color.clone() : new THREE.Color(0xffffff),
      map: src.map || null,
      normalMap: src.normalMap || null,
      normalScale: src.normalScale ? src.normalScale.clone() : new THREE.Vector2(1, 1),
      roughnessMap: src.roughnessMap || null,
      metalnessMap: src.metalnessMap || null,
      aoMap: src.aoMap || null,
      aoMapIntensity: src.aoMapIntensity !== undefined ? src.aoMapIntensity : 1.0,
      emissive: src.emissive ? src.emissive.clone() : new THREE.Color(0x000000),
      emissiveMap: src.emissiveMap || null,
      emissiveIntensity: src.emissiveIntensity !== undefined ? src.emissiveIntensity : 1.0,
      alphaMap: src.alphaMap || null,
      alphaTest: src.alphaTest || 0,
      roughness: typeof ex.roughness === "number" ? ex.roughness : src.roughness,
      metalness: typeof ex.metalness === "number" ? ex.metalness : src.metalness,
      envMapIntensity: typeof ex.envMapIntensity === "number" ? ex.envMapIntensity : (src.envMapIntensity !== undefined ? src.envMapIntensity : 1.0),
      vertexColors: !!src.vertexColors,
      transparent: typeof ex.transparent === "boolean" ? ex.transparent : !!src.transparent,
      opacity: typeof ex.opacity === "number" ? ex.opacity : (src.opacity !== undefined ? src.opacity : 1.0),
      depthWrite: typeof ex.depthWrite === "boolean" ? ex.depthWrite : src.depthWrite,
      side: ex.side !== undefined ? ex.side : src.side
    };
    if (typeof ex.transmission === "number") params.transmission = ex.transmission;
    if (typeof ex.thickness === "number") params.thickness = ex.thickness;
    if (typeof ex.ior === "number") params.ior = ex.ior;
    if (ex.attenuationColor !== undefined) {
      params.attenuationColor = ex.attenuationColor.isColor ? ex.attenuationColor.clone() : new THREE.Color(ex.attenuationColor);
    }
    if (typeof ex.attenuationDistance === "number") params.attenuationDistance = ex.attenuationDistance;
    if (typeof ex.sheen === "number") params.sheen = ex.sheen;
    if (typeof ex.sheenRoughness === "number") params.sheenRoughness = ex.sheenRoughness;
    if (ex.sheenColor !== undefined) {
      params.sheenColor = ex.sheenColor.isColor ? ex.sheenColor.clone() : new THREE.Color(ex.sheenColor);
    }
    if (typeof ex.clearcoat === "number") params.clearcoat = ex.clearcoat;
    if (typeof ex.clearcoatRoughness === "number") params.clearcoatRoughness = ex.clearcoatRoughness;
    if (typeof ex.specularIntensity === "number") params.specularIntensity = ex.specularIntensity;
    if (typeof ex.reflectivity === "number") params.reflectivity = ex.reflectivity;
    const pm = new THREE.MeshPhysicalMaterial(params);
    if (typeof ex.alphaToCoverage === "boolean") pm.alphaToCoverage = ex.alphaToCoverage;
    pm.userData = Object.assign({}, src.userData || {});
    if (typeof src.dispose === "function") src.dispose();
    return pm;
  }

  const FULLSCREEN_VERTEX = [
    "varying vec2 vUv;",
    "void main() {",
    "  vUv = uv;",
    "  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);",
    "}"
  ].join("\n");

  function createSsaoRawShader(THREE) {
    return {
      uniforms: {
        tDepth: { value: null },
        uDepthTexelSize: { value: new THREE.Vector2(1 / 640, 1 / 360) },
        uCameraNear: { value: 0.05 },
        uCameraFar: { value: 50.0 },
        uTanHalfFov: { value: 0.53 },
        uAspect: { value: 1.6 },
        uStrength: { value: 0.62 },
        uRadius: { value: 0.28 },
        uBias: { value: 0.014 },
        uMaxDist: { value: 14.0 },
        uContactRadius: { value: 0.0 },
        uContactStrength: { value: 0.0 }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: [
        "uniform sampler2D tDepth;",
        "uniform vec2 uDepthTexelSize;",
        "uniform float uCameraNear;",
        "uniform float uCameraFar;",
        "uniform float uTanHalfFov;",
        "uniform float uAspect;",
        "uniform float uStrength;",
        "uniform float uRadius;",
        "uniform float uBias;",
        "uniform float uMaxDist;",
        "uniform float uContactRadius;",
        "uniform float uContactStrength;",
        "varying vec2 vUv;",
        "float linearizeDepth(float d) {",
        "  float zNdc = d * 2.0 - 1.0;",
        "  return (2.0 * uCameraNear * uCameraFar) / (uCameraFar + uCameraNear - zNdc * (uCameraFar - uCameraNear));",
        "}",
        "vec2 snapDepthUv(vec2 uv) {",
        "  vec2 cuv = clamp(uv, uDepthTexelSize * 0.5, vec2(1.0) - uDepthTexelSize * 0.5);",
        "  return (floor(cuv / uDepthTexelSize) + 0.5) * uDepthTexelSize;",
        "}",
        "vec3 getViewPosSnapped(vec2 uv, out float rawD) {",
        "  vec2 suv = snapDepthUv(uv);",
        "  rawD = texture2D(tDepth, suv).r;",
        "  float z = linearizeDepth(rawD);",
        "  vec2 ndc = suv * 2.0 - 1.0;",
        "  return vec3(ndc.x * uAspect * uTanHalfFov * z, ndc.y * uTanHalfFov * z, -z);",
        "}",
        "vec3 reconstructNormal(vec2 uv, vec3 centerPos) {",
        "  vec2 tx = uDepthTexelSize;",
        "  float dTmp;",
        "  vec3 pL = getViewPosSnapped(uv - vec2(tx.x, 0.0), dTmp);",
        "  vec3 pR = getViewPosSnapped(uv + vec2(tx.x, 0.0), dTmp);",
        "  vec3 pD = getViewPosSnapped(uv - vec2(0.0, tx.y), dTmp);",
        "  vec3 pU = getViewPosSnapped(uv + vec2(0.0, tx.y), dTmp);",
        "  vec3 dX = (uv.x < tx.x) ? (pR - centerPos) : ((uv.x > 1.0 - tx.x) ? (centerPos - pL) : ((abs(pR.z - centerPos.z) < abs(centerPos.z - pL.z)) ? (pR - centerPos) : (centerPos - pL)));",
        "  vec3 dY = (uv.y < tx.y) ? (pU - centerPos) : ((uv.y > 1.0 - tx.y) ? (centerPos - pD) : ((abs(pU.z - centerPos.z) < abs(centerPos.z - pD.z)) ? (pU - centerPos) : (centerPos - pD)));",
        "  float lenX2 = dot(dX, dX);",
        "  float lenY2 = dot(dY, dY);",
        "  if (lenX2 < 1e-12 || lenY2 < 1e-12) return normalize(-centerPos);",
        "  vec3 n = cross(dX * inversesqrt(lenX2), dY * inversesqrt(lenY2));",
        "  float lenSq = dot(n, n);",
        "  if (lenSq < 1e-8) return normalize(-centerPos);",
        "  n *= inversesqrt(lenSq);",
        "  if (dot(n, centerPos) > 0.0) n = -n;",
        "  return n;",
        "}",
        "float ign(vec2 p) {",
        "  return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));",
        "}",
        "void main() {",
        "  vec2 uv = (floor(gl_FragCoord.xy) + 0.5) * uDepthTexelSize;",
        "  float rawD;",
        "  vec3 centerPos = getViewPosSnapped(uv, rawD);",
        "  if (rawD >= 0.9994 || uStrength <= 0.001) {",
        "    gl_FragColor = vec4(1.0);",
        "    return;",
        "  }",
        "  float centerZ = -centerPos.z;",
        "  if (centerZ >= uMaxDist) {",
        "    gl_FragColor = vec4(1.0);",
        "    return;",
        "  }",
        "  vec3 normal = reconstructNormal(uv, centerPos);",
        "  vec3 viewDir = normalize(-centerPos);",
        "  float ndotView = clamp(dot(normal, viewDir), 0.0, 1.0);",
        "  float adaptiveBias = uBias + centerZ * 0.0032 + (1.0 - ndotView) * 0.042;",
        "  float projRadius = (uRadius / max(centerZ, 0.14)) / max(uTanHalfFov * 2.0, 0.1);",
        "  float ssRadius = clamp(projRadius, uDepthTexelSize.y * 2.25, 0.052);",
        "  float randAngle = ign(gl_FragCoord.xy) * 6.2831853;",
        "  float occ = 0.0;",
        "  for (int i = 0; i < 16; i++) {",
        "    float fi = float(i);",
        "    float r = sqrt((fi + 0.5) / 16.0) * ssRadius;",
        "    float theta = fi * 2.39996323 + randAngle;",
        "    vec2 sUv = uv + vec2(cos(theta) / max(uAspect, 0.2), sin(theta)) * r;",
        "    float sRawD;",
        "    vec3 sPos = getViewPosSnapped(sUv, sRawD);",
        "    if (sRawD >= 0.9994) continue;",
        "    vec3 v = sPos - centerPos;",
        "    float dist2 = dot(v, v);",
        "    if (dist2 < 1e-6) continue;",
        "    float dist = sqrt(dist2);",
        "    float ndotv = dot(normal, v) / dist;",
        "    float rangeFade = 1.0 - smoothstep(uRadius * 0.42, uRadius * 1.48, dist);",
        "    float atten = 1.0 / (1.0 + dist2 * 1.35);",
        "    occ += max(0.0, ndotv - adaptiveBias) * rangeFade * atten;",
        "  }",
        "  float rawAo = clamp((occ / 16.0) * 3.15, 0.0, 1.0);",
        "  if (uContactRadius > 0.0) {",
        "    float cRadius = clamp((uContactRadius / max(centerZ, 0.14)) / max(uTanHalfFov * 2.0, 0.1), uDepthTexelSize.y * 1.5, 0.02);",
        "    float cOcc = 0.0;",
        "    for (int j = 0; j < 6; j++) {",
        "      float fj = float(j);",
        "      float r = sqrt((fj + 0.5) / 6.0) * cRadius;",
        "      float theta = fj * 2.39996323 + randAngle + 1.3;",
        "      float sRawD;",
        "      vec3 sPos = getViewPosSnapped(uv + vec2(cos(theta) / max(uAspect, 0.2), sin(theta)) * r, sRawD);",
        "      if (sRawD >= 0.9994) continue;",
        "      vec3 v = sPos - centerPos;",
        "      float dist = length(v);",
        "      if (dist < 1e-3) continue;",
        "      float fade = 1.0 - smoothstep(uContactRadius * 0.5, uContactRadius * 1.5, dist);",
        "      cOcc += max(0.0, dot(normal, v) / dist - adaptiveBias) * fade;",
        "    }",
        "    rawAo = 1.0 - (1.0 - rawAo) * (1.0 - clamp((cOcc / 6.0) * 3.15, 0.0, 1.0) * uContactStrength);",
        "  }",
        "  float distFade = 1.0 - smoothstep(uMaxDist * 0.65, uMaxDist, centerZ);",
        "  float ao = 1.0 - clamp(rawAo * uStrength * distFade, 0.0, 0.68);",
        "  gl_FragColor = vec4(ao, ao, ao, 1.0);",
        "}"
      ].join("\n"),
      depthWrite: false,
      depthTest: false
    };
  }

  function createSsaoBilateralBlurShader(THREE) {
    return {
      uniforms: {
        tAo: { value: null },
        tDepth: { value: null },
        uDirection: { value: new THREE.Vector2(1 / 640, 0) },
        uDepthTexelSize: { value: new THREE.Vector2(1 / 640, 1 / 360) },
        uCameraNear: { value: 0.05 },
        uCameraFar: { value: 50.0 }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: [
        "uniform sampler2D tAo;",
        "uniform sampler2D tDepth;",
        "uniform vec2 uDirection;",
        "uniform vec2 uDepthTexelSize;",
        "uniform float uCameraNear;",
        "uniform float uCameraFar;",
        "varying vec2 vUv;",
        "float linearizeDepth(float d) {",
        "  float zNdc = d * 2.0 - 1.0;",
        "  return (2.0 * uCameraNear * uCameraFar) / (uCameraFar + uCameraNear - zNdc * (uCameraFar - uCameraNear));",
        "}",
        "void main() {",
        "  vec2 uv = (floor(gl_FragCoord.xy) + 0.5) * uDepthTexelSize;",
        "  float rawD = texture2D(tDepth, uv).r;",
        "  float centerAo = texture2D(tAo, uv).r;",
        "  if (rawD >= 0.9994) {",
        "    gl_FragColor = vec4(1.0);",
        "    return;",
        "  }",
        "  float centerZ = linearizeDepth(rawD);",
        "  vec2 uvMin = uDepthTexelSize * 0.5;",
        "  vec2 uvMax = vec2(1.0) - uvMin;",
        "  float zP = linearizeDepth(texture2D(tDepth, clamp(uv + uDirection, uvMin, uvMax)).r);",
        "  float zM = linearizeDepth(texture2D(tDepth, clamp(uv - uDirection, uvMin, uvMax)).r);",
        "  float dP = zP - centerZ;",
        "  float dM = centerZ - zM;",
        "  float slopeZ = (abs(dP) < abs(dM)) ? dP : dM;",
        "  float maxSlope = max(centerZ * 0.065, 0.055);",
        "  slopeZ = clamp(slopeZ, -maxSlope, maxSlope);",
        "  float depthTol = max(centerZ * 0.028, 0.036);",
        "  float absTol = max(centerZ * 0.16, 0.22);",
        "  float aoSum = centerAo;",
        "  float wSum = 1.0;",
        "  for (int i = 1; i <= 4; i++) {",
        "    float fi = float(i);",
        "    float spatialW = exp(-(fi * fi) / 9.68);",
        "    for (int s = -1; s <= 1; s += 2) {",
        "      float fs = float(s) * fi;",
        "      vec2 sUv = clamp(uv + uDirection * fs, uvMin, uvMax);",
        "      float sRawD = texture2D(tDepth, sUv).r;",
        "      if (sRawD >= 0.9994) continue;",
        "      float sZ = linearizeDepth(sRawD);",
        "      float expectedZ = centerZ + slopeZ * fs;",
        "      float dzPlane = abs(sZ - expectedZ) / depthTol;",
        "      float dzAbs = abs(sZ - centerZ) / absTol;",
        "      float edgeW = exp(-(dzPlane * dzPlane * 2.2 + dzAbs * dzAbs * 0.55));",
        "      float w = spatialW * edgeW;",
        "      aoSum += texture2D(tAo, sUv).r * w;",
        "      wSum += w;",
        "    }",
        "  }",
        "  float outAo = clamp(aoSum / max(wSum, 0.0001), 0.0, 1.0);",
        "  gl_FragColor = vec4(outAo, outAo, outAo, 1.0);",
        "}"
      ].join("\n"),
      depthWrite: false,
      depthTest: false
    };
  }

  function createSsaoShader(THREE) {
    return {
      uniforms: {
        tDiffuse: { value: null },
        tDepth: { value: null },
        tAo: { value: null },
        uUseDenoisedAo: { value: 0.0 },
        uDepthTexelSize: { value: new THREE.Vector2(1 / 640, 1 / 360) },
        uCameraNear: { value: 0.05 },
        uCameraFar: { value: 50.0 },
        uTanHalfFov: { value: 0.53 },
        uAspect: { value: 1.6 },
        uStrength: { value: 0.62 },
        uRadius: { value: 0.28 },
        uBias: { value: 0.014 },
        uMaxDist: { value: 14.0 }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: [
        "uniform sampler2D tDiffuse;",
        "uniform sampler2D tDepth;",
        "uniform sampler2D tAo;",
        "uniform float uUseDenoisedAo;",
        "uniform vec2 uDepthTexelSize;",
        "uniform float uCameraNear;",
        "uniform float uCameraFar;",
        "uniform float uTanHalfFov;",
        "uniform float uAspect;",
        "uniform float uStrength;",
        "uniform float uRadius;",
        "uniform float uBias;",
        "uniform float uMaxDist;",
        "varying vec2 vUv;",
        "float linearizeDepth(float d) {",
        "  float zNdc = d * 2.0 - 1.0;",
        "  return (2.0 * uCameraNear * uCameraFar) / (uCameraFar + uCameraNear - zNdc * (uCameraFar - uCameraNear));",
        "}",
        "vec2 snapDepthUv(vec2 uv) {",
        "  vec2 cuv = clamp(uv, uDepthTexelSize * 0.5, vec2(1.0) - uDepthTexelSize * 0.5);",
        "  return (floor(cuv / uDepthTexelSize) + 0.5) * uDepthTexelSize;",
        "}",
        "vec3 getViewPos(vec2 uv) {",
        "  vec2 suv = snapDepthUv(uv);",
        "  float z = linearizeDepth(texture2D(tDepth, suv).r);",
        "  vec2 ndc = suv * 2.0 - 1.0;",
        "  return vec3(ndc.x * uAspect * uTanHalfFov * z, ndc.y * uTanHalfFov * z, -z);",
        "}",
        "vec3 reconstructNormal(vec2 uv, vec3 centerPos) {",
        "  vec2 tx = uDepthTexelSize;",
        "  vec3 pL = getViewPos(uv - vec2(tx.x, 0.0));",
        "  vec3 pR = getViewPos(uv + vec2(tx.x, 0.0));",
        "  vec3 pD = getViewPos(uv - vec2(0.0, tx.y));",
        "  vec3 pU = getViewPos(uv + vec2(0.0, tx.y));",
        "  vec3 dX = (uv.x < tx.x) ? (pR - centerPos) : ((uv.x > 1.0 - tx.x) ? (centerPos - pL) : ((abs(pR.z - centerPos.z) < abs(centerPos.z - pL.z)) ? (pR - centerPos) : (centerPos - pL)));",
        "  vec3 dY = (uv.y < tx.y) ? (pU - centerPos) : ((uv.y > 1.0 - tx.y) ? (centerPos - pD) : ((abs(pU.z - centerPos.z) < abs(centerPos.z - pD.z)) ? (pU - centerPos) : (centerPos - pD)));",
        "  float lenX2 = dot(dX, dX);",
        "  float lenY2 = dot(dY, dY);",
        "  if (lenX2 < 1e-12 || lenY2 < 1e-12) return normalize(-centerPos);",
        "  vec3 n = cross(dX * inversesqrt(lenX2), dY * inversesqrt(lenY2));",
        "  float lenSq = dot(n, n);",
        "  if (lenSq < 1e-8) return normalize(-centerPos);",
        "  n *= inversesqrt(lenSq);",
        "  if (dot(n, centerPos) > 0.0) n = -n;",
        "  return n;",
        "}",
        "float sampleBilateralUpsampledAo(vec2 uv, float centerZ) {",
        "  vec2 texCoord = uv / uDepthTexelSize - 0.5;",
        "  vec2 baseIdx = floor(texCoord);",
        "  vec2 f = clamp(texCoord - baseIdx, vec2(0.0), vec2(1.0));",
        "  vec2 uvMin = uDepthTexelSize * 0.5;",
        "  vec2 uvMax = vec2(1.0) - uvMin;",
        "  vec2 uv00 = clamp((baseIdx + vec2(0.5, 0.5)) * uDepthTexelSize, uvMin, uvMax);",
        "  vec2 uv10 = clamp((baseIdx + vec2(1.5, 0.5)) * uDepthTexelSize, uvMin, uvMax);",
        "  vec2 uv01 = clamp((baseIdx + vec2(0.5, 1.5)) * uDepthTexelSize, uvMin, uvMax);",
        "  vec2 uv11 = clamp((baseIdx + vec2(1.5, 1.5)) * uDepthTexelSize, uvMin, uvMax);",
        "  float tol = max(centerZ * 0.055, 0.06);",
        "  float z00 = linearizeDepth(texture2D(tDepth, uv00).r);",
        "  float z10 = linearizeDepth(texture2D(tDepth, uv10).r);",
        "  float z01 = linearizeDepth(texture2D(tDepth, uv01).r);",
        "  float z11 = linearizeDepth(texture2D(tDepth, uv11).r);",
        "  float w00 = (1.0 - f.x) * (1.0 - f.y) * exp(-pow((z00 - centerZ) / tol, 2.0) * 2.6);",
        "  float w10 = f.x * (1.0 - f.y) * exp(-pow((z10 - centerZ) / tol, 2.0) * 2.6);",
        "  float w01 = (1.0 - f.x) * f.y * exp(-pow((z01 - centerZ) / tol, 2.0) * 2.6);",
        "  float w11 = f.x * f.y * exp(-pow((z11 - centerZ) / tol, 2.0) * 2.6);",
        "  float wSum = w00 + w10 + w01 + w11;",
        "  if (wSum < 1e-4) return texture2D(tAo, snapDepthUv(uv)).r;",
        "  float ao00 = texture2D(tAo, uv00).r;",
        "  float ao10 = texture2D(tAo, uv10).r;",
        "  float ao01 = texture2D(tAo, uv01).r;",
        "  float ao11 = texture2D(tAo, uv11).r;",
        "  return clamp((ao00 * w00 + ao10 * w10 + ao01 * w01 + ao11 * w11) / wSum, 0.0, 1.0);",
        "}",
        "void main() {",
        "  vec4 baseSample = texture2D(tDiffuse, vUv);",
        "  float rawD = texture2D(tDepth, vUv).r;",
        "  if (rawD >= 0.9994 || uStrength <= 0.001) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  float centerZ = linearizeDepth(rawD);",
        "  if (centerZ >= uMaxDist) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  float ao = 1.0;",
        "  if (uUseDenoisedAo > 0.5) {",
        "    ao = sampleBilateralUpsampledAo(vUv, centerZ);",
        "  } else {",
        "    vec2 suv = snapDepthUv(vUv);",
        "    vec3 centerPos = getViewPos(suv);",
        "    vec3 normal = reconstructNormal(suv, centerPos);",
        "    float projRadius = (uRadius / max(centerZ, 0.14)) / max(uTanHalfFov * 2.0, 0.1);",
        "    float ssRadius = clamp(projRadius, uDepthTexelSize.y * 1.75, 0.046);",
        "    float occ = 0.0;",
        "    for (int i = 0; i < 12; i++) {",
        "      float fi = float(i);",
        "      float r = sqrt((fi + 0.5) / 12.0) * ssRadius;",
        "      float theta = fi * 2.39996323;",
        "      vec2 sUv = suv + vec2(cos(theta) / max(uAspect, 0.2), sin(theta)) * r;",
        "      vec3 sPos = getViewPos(sUv);",
        "      vec3 v = sPos - centerPos;",
        "      float dist2 = dot(v, v);",
        "      if (dist2 < 1e-6) continue;",
        "      float dist = sqrt(dist2);",
        "      float ndotv = dot(normal, v) / dist;",
        "      float rangeFade = 1.0 - smoothstep(uRadius * 0.42, uRadius * 1.45, dist);",
        "      float atten = 1.0 / (1.0 + dist2 * 1.35);",
        "      occ += max(0.0, ndotv - uBias) * rangeFade * atten;",
        "    }",
        "    float rawAo = clamp((occ / 12.0) * 3.05, 0.0, 1.0);",
        "    float distFade = 1.0 - smoothstep(uMaxDist * 0.65, uMaxDist, centerZ);",
        "    ao = 1.0 - clamp(rawAo * uStrength * distFade, 0.0, 0.68);",
        "  }",
        "  vec3 col = baseSample.rgb;",
        "  vec3 albedoEst = clamp(col / (col + vec3(0.35)), vec3(0.0), vec3(1.0));",
        "  vec3 multiBounceAo = mix(vec3(ao), vec3(1.0) - (1.0 - ao) * (1.0 - 0.36 * albedoEst), 0.55);",
        "  float hdrMask = smoothstep(1.15, 2.25, max(col.r, max(col.g, col.b)));",
        "  vec3 finalAo = mix(multiBounceAo, vec3(1.0), hdrMask);",
        "  gl_FragColor = vec4(col * finalAo, baseSample.a);",
        "}"
      ].join("\n")
    };
  }

  function createSsrShader(THREE) {
    return {
      uniforms: {
        tDiffuse: { value: null },
        tDepth: { value: null },
        uTexelSize: { value: new THREE.Vector2(1 / 1280, 1 / 720) },
        uDepthTexelSize: { value: new THREE.Vector2(1 / 640, 1 / 360) },
        uCameraNear: { value: 0.05 },
        uCameraFar: { value: 50.0 },
        uTanHalfFov: { value: 0.53 },
        uAspect: { value: 1.6 },
        uViewWorldUp: { value: new THREE.Vector3(0.0, 1.0, 0.0) },
        uStrength: { value: 0.24 },
        uMaxSteps: { value: 18.0 },
        uThickness: { value: 0.16 },
        uMaxDist: { value: 24.0 },
        uMaxRayDist: { value: 6.0 }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: [
        "uniform sampler2D tDiffuse;",
        "uniform sampler2D tDepth;",
        "uniform vec2 uTexelSize;",
        "uniform vec2 uDepthTexelSize;",
        "uniform float uCameraNear;",
        "uniform float uCameraFar;",
        "uniform float uTanHalfFov;",
        "uniform float uAspect;",
        "uniform vec3 uViewWorldUp;",
        "uniform float uStrength;",
        "uniform float uMaxSteps;",
        "uniform float uThickness;",
        "uniform float uMaxDist;",
        "uniform float uMaxRayDist;",
        "varying vec2 vUv;",
        "float linearizeDepth(float d) {",
        "  float zNdc = d * 2.0 - 1.0;",
        "  return (2.0 * uCameraNear * uCameraFar) / (uCameraFar + uCameraNear - zNdc * (uCameraFar - uCameraNear));",
        "}",
        "vec2 snapDepthUv(vec2 uv) {",
        "  vec2 cuv = clamp(uv, uDepthTexelSize * 0.5, vec2(1.0) - uDepthTexelSize * 0.5);",
        "  return (floor(cuv / uDepthTexelSize) + 0.5) * uDepthTexelSize;",
        "}",
        "vec3 getViewPos(vec2 uv) {",
        "  vec2 suv = snapDepthUv(uv);",
        "  float z = linearizeDepth(texture2D(tDepth, suv).r);",
        "  vec2 ndc = suv * 2.0 - 1.0;",
        "  return vec3(ndc.x * uAspect * uTanHalfFov * z, ndc.y * uTanHalfFov * z, -z);",
        "}",
        "vec2 projectToUv(vec3 p) {",
        "  float invZ = 1.0 / max(-p.z, 0.001);",
        "  vec2 ndc = vec2(p.x / max(uAspect * uTanHalfFov, 0.001), p.y / max(uTanHalfFov, 0.001)) * invZ;",
        "  return ndc * 0.5 + 0.5;",
        "}",
        "float ign(vec2 p) {",
        "  return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));",
        "}",
        "void main() {",
        "  vec4 baseSample = texture2D(tDiffuse, vUv);",
        "  if (uStrength <= 0.001) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  vec2 suv = snapDepthUv(vUv);",
        "  float rawD = texture2D(tDepth, suv).r;",
        "  if (rawD >= 0.9994) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  float centerZ = linearizeDepth(rawD);",
        "  if (centerZ >= uMaxDist) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  vec2 ndc = suv * 2.0 - 1.0;",
        "  vec3 centerPos = vec3(ndc.x * uAspect * uTanHalfFov * centerZ, ndc.y * uTanHalfFov * centerZ, -centerZ);",
        "  vec2 tx = uDepthTexelSize;",
        "  vec3 pL = getViewPos(suv - vec2(tx.x, 0.0));",
        "  vec3 pR = getViewPos(suv + vec2(tx.x, 0.0));",
        "  vec3 pD = getViewPos(suv - vec2(0.0, tx.y));",
        "  vec3 pU = getViewPos(suv + vec2(0.0, tx.y));",
        "  float dzL = abs(centerPos.z - pL.z);",
        "  float dzR = abs(pR.z - centerPos.z);",
        "  float dzD = abs(centerPos.z - pD.z);",
        "  float dzU = abs(pU.z - centerPos.z);",
        "  vec3 dX = (suv.x < tx.x) ? (pR - centerPos) : ((suv.x > 1.0 - tx.x) ? (centerPos - pL) : ((dzR < dzL) ? (pR - centerPos) : (centerPos - pL)));",
        "  vec3 dY = (suv.y < tx.y) ? (pU - centerPos) : ((suv.y > 1.0 - tx.y) ? (centerPos - pD) : ((dzU < dzD) ? (pU - centerPos) : (centerPos - pD)));",
        "  float lenX2 = dot(dX, dX);",
        "  float lenY2 = dot(dY, dY);",
        "  if (lenX2 < 1e-12 || lenY2 < 1e-12) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  vec3 normal = cross(dX * inversesqrt(lenX2), dY * inversesqrt(lenY2));",
        "  float lenSq = dot(normal, normal);",
        "  if (lenSq < 1e-8) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  normal *= inversesqrt(lenSq);",
        "  if (dot(normal, centerPos) > 0.0) normal = -normal;",
        "  float worldUpDot = dot(normal, uViewWorldUp);",
        "  float upMask = smoothstep(0.65, 0.88, worldUpDot);",
        "  if (upMask < 0.015) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  float minStepDz = min(dzL, dzR) + min(dzD, dzU);",
        "  float planarTol = max(centerZ * 0.045, 0.032);",
        "  float planarMask = 1.0 - smoothstep(planarTol * 0.65, planarTol * 1.45, minStepDz);",
        "  if (planarMask < 0.02) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  vec3 viewRay = normalize(centerPos);",
        "  vec3 viewDir = -viewRay;",
        "  float ndotv = clamp(dot(normal, viewDir), 0.0, 1.0);",
        "  float grazing = pow(1.0 - ndotv, 3.2);",
        "  float fresnel = mix(0.28, 1.0, grazing);",
        "  vec3 reflDir = normalize(reflect(viewRay, normal));",
        "  if (dot(reflDir, normal) <= 0.01) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  float dirFade = smoothstep(0.18, -0.10, reflDir.z);",
        "  if (dirFade < 0.01) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  float hdrPeak = max(baseSample.r, max(baseSample.g, baseSample.b));",
        "  float hdrSuppress = 1.0 - smoothstep(1.25, 2.35, hdrPeak);",
        "  if (hdrSuppress < 0.01) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  vec3 rayOrigin = centerPos + normal * max(centerZ * 0.012, 0.018);",
        "  float rayLen = min(uMaxRayDist, max(centerZ * 1.45, 1.8));",
        "  float jitter = ign(gl_FragCoord.xy);",
        "  float stepsF = clamp(uMaxSteps, 8.0, 20.0);",
        "  float prevT = 0.0;",
        "  float hitT = -1.0;",
        "  vec2 hitUv = vec2(0.0);",
        "  for (int i = 0; i < 20; i++) {",
        "    float fi = float(i);",
        "    if (fi >= stepsF) break;",
        "    float frac = (fi + 0.35 + jitter * 0.65) / stepsF;",
        "    float currT = rayLen * (0.26 * frac + 0.74 * frac * frac);",
        "    vec3 samplePos = rayOrigin + reflDir * currT;",
        "    if (samplePos.z >= -uCameraNear * 1.15) break;",
        "    vec2 sUv = projectToUv(samplePos);",
        "    if (sUv.x < 0.002 || sUv.x > 0.998 || sUv.y < 0.002 || sUv.y > 0.998) break;",
        "    float rawSampleD = texture2D(tDepth, snapDepthUv(sUv)).r;",
        "    float sceneZ = linearizeDepth(rawSampleD);",
        "    float rayZ = -samplePos.z;",
        "    float depthDiff = rayZ - sceneZ;",
        "    float thickness = uThickness + sceneZ * 0.055 + (currT - prevT) * 0.65;",
        "    if (rawSampleD < 0.9994 && depthDiff > 0.0 && depthDiff < thickness) {",
        "      float loT = prevT;",
        "      float hiT = currT;",
        "      vec2 bestUv = sUv;",
        "      for (int b = 0; b < 3; b++) {",
        "        float midT = 0.5 * (loT + hiT);",
        "        vec3 midPos = rayOrigin + reflDir * midT;",
        "        vec2 midUv = projectToUv(midPos);",
        "        float midRawD = texture2D(tDepth, snapDepthUv(midUv)).r;",
        "        float midSceneZ = linearizeDepth(midRawD);",
        "        float midDiff = (-midPos.z) - midSceneZ;",
        "        if (midRawD < 0.9994 && midDiff > 0.0 && midDiff < thickness) {",
        "          hiT = midT;",
        "          bestUv = midUv;",
        "        } else {",
        "          loT = midT;",
        "        }",
        "      }",
        "      hitT = hiT;",
        "      hitUv = bestUv;",
        "      break;",
        "    }",
        "    prevT = currT;",
        "  }",
        "  if (hitT < 0.015) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  vec2 edgeDist = min(hitUv, vec2(1.0) - hitUv);",
        "  float edgeFade = smoothstep(0.0, 0.08, min(edgeDist.x, edgeDist.y));",
        "  if (edgeFade < 0.005) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  float rayFrac = clamp(hitT / max(rayLen, 0.001), 0.0, 1.0);",
        "  float travelFade = 1.0 - smoothstep(0.55, 1.0, rayFrac);",
        "  float camDistFade = 1.0 - smoothstep(uMaxDist * 0.68, uMaxDist, centerZ);",
        "  vec2 blurOff = uTexelSize * (1.25 + rayFrac * 2.75);",
        "  vec3 reflCol = texture2D(tDiffuse, hitUv).rgb * 0.40;",
        "  reflCol += texture2D(tDiffuse, clamp(hitUv + vec2(blurOff.x, blurOff.y), vec2(0.001), vec2(0.999))).rgb * 0.15;",
        "  reflCol += texture2D(tDiffuse, clamp(hitUv + vec2(-blurOff.x, blurOff.y), vec2(0.001), vec2(0.999))).rgb * 0.15;",
        "  reflCol += texture2D(tDiffuse, clamp(hitUv + vec2(blurOff.x, -blurOff.y), vec2(0.001), vec2(0.999))).rgb * 0.15;",
        "  reflCol += texture2D(tDiffuse, clamp(hitUv + vec2(-blurOff.x, -blurOff.y), vec2(0.001), vec2(0.999))).rgb * 0.15;",
        "  reflCol = min(reflCol, vec3(2.8));",
        "  float reflAmount = clamp(uStrength * upMask * planarMask * hdrSuppress * fresnel * edgeFade * travelFade * camDistFade * dirFade, 0.0, 0.42);",
        "  vec3 outCol = mix(baseSample.rgb, reflCol, reflAmount);",
        "  gl_FragColor = vec4(outCol, baseSample.a);",
        "}"
      ].join("\n")
    };
  }

  // Autofocus: one pixel holding the smoothed focus (in diopters, 1/m) taken from the depth under the crosshair
  function createCenterFocusShader(THREE) {
    return {
      uniforms: {
        tDepth: { value: null },
        tPrev: { value: null },
        uTexelSize: { value: new THREE.Vector2(1 / 640, 1 / 360) },
        uCameraNear: { value: 0.05 },
        uCameraFar: { value: 50.0 },
        uFallbackDist: { value: 2.0 },
        uSeedDiopter: { value: 0.5 },
        uReset: { value: 1.0 },
        uBlend: { value: 1.0 },
        uFocusUv: { value: new THREE.Vector2(0.5, 0.5) }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: [
        "uniform sampler2D tDepth;",
        "uniform sampler2D tPrev;",
        "uniform vec2 uTexelSize;",
        "uniform float uCameraNear;",
        "uniform float uCameraFar;",
        "uniform float uFallbackDist;",
        "uniform float uSeedDiopter;",
        "uniform float uReset;",
        "uniform float uBlend;",
        "uniform vec2 uFocusUv;",
        "varying vec2 vUv;",
        "float linZ(vec2 uv) {",
        "  float zNdc = texture2D(tDepth, uv).r * 2.0 - 1.0;",
        "  return (2.0 * uCameraNear * uCameraFar) / (uCameraFar + uCameraNear - zNdc * (uCameraFar - uCameraNear));",
        "}",
        "void main() {",
        "  vec2 c = uFocusUv;",
        "  vec2 o = uTexelSize * 3.0;",
        "  float z = min(min(linZ(c), linZ(c + vec2(o.x, 0.0))), min(linZ(c - vec2(o.x, 0.0)), min(linZ(c + vec2(0.0, o.y)), linZ(c - vec2(0.0, o.y)))));",
        "  if (z > uCameraFar * 0.98) z = uFallbackDist;",
        "  float target = 1.0 / clamp(z, 0.28, 65.0);",
        "  float prev = uReset > 0.5 ? uSeedDiopter : texture2D(tPrev, vec2(0.5)).r;",
        "  gl_FragColor = vec4(mix(prev, target, uBlend), 0.0, 0.0, 1.0);",
        "}"
      ].join("\n")
    };
  }

  function createBokehDofShader(THREE) {
    return {
      uniforms: {
        tDiffuse: { value: null },
        tDepth: { value: null },
        tFocus: { value: null },
        uAutoFocus: { value: 0.0 },
        uTexelSize: { value: new THREE.Vector2(1 / 1280, 1 / 720) },
        uCameraNear: { value: 0.05 },
        uCameraFar: { value: 50.0 },
        uFocusDist: { value: 1.05 },
        uApertureRange: { value: 1.2 },
        uMaxBlur: { value: 0.90 },
        uMaxRadiusPx: { value: 5.2 },
        uNearScale: { value: 0.50 },
        uCloseFocus: { value: 0.0 },
        uSharpNear: { value: 0.0 }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: [
        "uniform sampler2D tDiffuse;",
        "uniform sampler2D tDepth;",
        "uniform sampler2D tFocus;",
        "uniform float uAutoFocus;",
        "uniform vec2 uTexelSize;",
        "uniform float uCameraNear;",
        "uniform float uCameraFar;",
        "uniform float uFocusDist;",
        "uniform float uApertureRange;",
        "uniform float uMaxBlur;",
        "uniform float uMaxRadiusPx;",
        "uniform float uNearScale;",
        "uniform float uSharpNear;",
        "uniform float uCloseFocus;",
        "varying vec2 vUv;",
        "float gFocus;",
        "float gNearScale;",
        "float linearizeDepth(float d) {",
        "  float zNdc = d * 2.0 - 1.0;",
        "  return (2.0 * uCameraNear * uCameraFar) / (uCameraFar + uCameraNear - zNdc * (uCameraFar - uCameraNear));",
        "}",
        "float computeCoC(float z) {",
        "  float raw = abs(z - gFocus) / max(z * uApertureRange, 0.001);",
        // A real lens blurs in proportion to 1 / focus distance: close focus (a gauge at half a meter) throws the
        // background much further out of focus than room-scale focus, which the aperture values were tuned for.
        // Only in stations and close-ups (uCloseFocus): while walking, eyes refocus at once and blur reads as a camera.
        "  raw *= mix(1.0, clamp(1.2 / max(gFocus, 0.05), 1.0, 3.0), uCloseFocus);",
        "  if (z < gFocus) raw *= gNearScale;",
        "  raw = max(0.0, raw - 0.045);",
        // Close work (the bench mat): everything within uSharpNear meters stays sharp, as eyes refocusing would
        // see it; blur only fades in over the next 0.8 m, so just the far wall goes soft.
        "  raw *= smoothstep(uSharpNear, uSharpNear + 0.8, z) * step(0.001, uSharpNear) + (1.0 - step(0.001, uSharpNear));",
        "  return clamp(raw, 0.0, uMaxBlur);",
        "}",
        "float ign(vec2 p) {",
        "  return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));",
        "}",
        "void main() {",
        "  vec4 centerSample = texture2D(tDiffuse, vUv);",
        // Autofocus: focus on what the crosshair rests on, and never blur what is nearer than it
        "  gFocus = uAutoFocus > 0.5 ? 1.0 / max(texture2D(tFocus, vec2(0.5)).r, 0.0154) : uFocusDist;",
        "  gNearScale = uAutoFocus > 0.5 ? 0.0 : uNearScale;",
        "  if (uMaxBlur <= 0.001 || uMaxRadiusPx <= 0.1) {",
        "    gl_FragColor = centerSample;",
        "    return;",
        "  }",
        "  float centerZ = linearizeDepth(texture2D(tDepth, vUv).r);",
        "  float centerCoC = computeCoC(centerZ);",
        "  if (centerCoC < 0.015) {",
        "    gl_FragColor = centerSample;",
        "    return;",
        "  }",
        "  vec2 maxOffset = uTexelSize * uMaxRadiusPx;",
        "  vec3 accCol = centerSample.rgb;",
        "  float totalWeight = 1.0;",
        "  float angleJitter = ign(gl_FragCoord.xy) * 0.45;",
        "  for (int i = 0; i < 16; i++) {",
        "    float fi = float(i);",
        "    float rNorm = sqrt((fi + 0.5) / 16.0);",
        "    float angle = fi * 2.39996323 + angleJitter;",
        "    vec2 dir = vec2(cos(angle), sin(angle));",
        "    vec2 sUv = clamp(vUv + dir * (rNorm * centerCoC * maxOffset), vec2(0.001), vec2(0.999));",
        "    float sZ = linearizeDepth(texture2D(tDepth, sUv).r);",
        "    float sCoC = computeCoC(sZ);",
        "    float w = 1.0;",
        "    if (sZ < centerZ - 0.06) {",
        "      w = smoothstep(0.02, max(centerCoC, 0.08), sCoC);",
        "    } else {",
        "      w = clamp(sCoC / max(centerCoC, 0.05), 0.18, 1.0);",
        "    }",
        "    vec3 sCol = texture2D(tDiffuse, sUv).rgb;",
        "    float lum = dot(sCol, vec3(0.2126, 0.7152, 0.0722));",
        "    float bokehBoost = 1.0 + smoothstep(0.95, 2.6, lum) * 0.60 * centerCoC;",
        "    w *= bokehBoost;",
        "    accCol += sCol * w;",
        "    totalWeight += w;",
        "  }",
        "  gl_FragColor = vec4(accCol / max(totalWeight, 0.0001), centerSample.a);",
        "}"
      ].join("\n")
    };
  }

  function createDslrGradeShader(THREE) {
    return {
      uniforms: {
        tDiffuse: { value: null },
        uExposure: { value: 1.06 },
        uContrast: { value: 0.20 },
        uSaturation: { value: 1.09 },
        uVignette: { value: 0.07 },
        uChroma: { value: 0.00055 },
        uGrain: { value: 0.03 },
        uTime: { value: 0.0 },
        uWarmth: { value: 0.0 },
        uHighlightHue: { value: 0.0 },
        uShadowTint: { value: new THREE.Vector3(1.01, 0.985, 0.95) },
        uHighlightTint: { value: new THREE.Vector3(1.03, 0.995, 0.945) }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: [
        "uniform sampler2D tDiffuse;",
        "uniform float uExposure;",
        "uniform float uContrast;",
        "uniform float uSaturation;",
        "uniform float uVignette;",
        "uniform float uChroma;",
        "uniform float uGrain;",
        "uniform float uTime;",
        "uniform float uWarmth;",
        "uniform float uHighlightHue;",
        "uniform vec3 uShadowTint;",
        "uniform vec3 uHighlightTint;",
        "varying vec2 vUv;",
        // The same ACES fit and sRGB encoding three.js applies to the path tracer's frames, so both renderers share one display transform
        "vec3 acesFilm(vec3 x) {",
        "  const mat3 inMat = mat3(vec3(0.59719, 0.07600, 0.02840), vec3(0.35458, 0.90834, 0.13383), vec3(0.04823, 0.01566, 0.83777));",
        "  const mat3 outMat = mat3(vec3(1.60475, -0.10208, -0.00327), vec3(-0.53108, 1.10813, -0.07276), vec3(-0.07367, -0.00605, 1.07602));",
        "  vec3 v = inMat * (x / 0.6);",
        "  v = (v * (v + 0.0245786) - 0.000090537) / (v * (0.983729 * v + 0.4329510) + 0.238081);",
        "  return clamp(outMat * v, 0.0, 1.0);",
        "}",
        "vec3 srgbEncode(vec3 c) {",
        "  return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c));",
        "}",
        "float hash12(vec2 p) {",
        "  vec3 p3 = fract(vec3(p.xyx) * 0.1031);",
        "  p3 += dot(p3, p3.yzx + 33.33);",
        "  return fract((p3.x + p3.y) * p3.z);",
        "}",
        "void main() {",
        "  vec2 centered = vUv - 0.5;",
        "  float r2 = dot(centered, centered);",
        "  vec2 caOff = centered * (uChroma * (0.35 + 2.25 * r2));",
        "  float r = texture2D(tDiffuse, clamp(vUv + caOff, vec2(0.0), vec2(1.0))).r;",
        "  float g = texture2D(tDiffuse, vUv).g;",
        "  float b = texture2D(tDiffuse, clamp(vUv - caOff, vec2(0.0), vec2(1.0))).b;",
        "  vec3 col = vec3(r, g, b) * uExposure;",
        // Bright highlights keep their hue: the per-channel curve bleaches a sunlit green panel to beige, while a
        // camera's highlight roll-off keeps it green. Above about 1.0 the result moves toward the same curve
        // applied to the brightest channel with the color's ratios kept, by uHighlightHue.
        "  float hMax = max(max(col.r, col.g), col.b);",
        "  vec3 hueKept = col * (acesFilm(vec3(hMax)).g / max(hMax, 1e-4));",
        "  col = mix(acesFilm(col), clamp(hueKept, 0.0, 1.0), smoothstep(1.0, 4.0, hMax) * uHighlightHue);",
        "  float lum = dot(col, vec3(0.2126, 0.7152, 0.0722));",
        "  vec3 shTint = mix(uShadowTint, vec3(1.03, 0.985, 0.925), uWarmth);",
        "  vec3 hiTint = mix(uHighlightTint, vec3(1.07, 1.00, 0.90), uWarmth);",
        "  col *= mix(shTint, hiTint, smoothstep(0.10, 0.80, lum));",
        "  col = clamp(mix(col, col * col * (3.0 - 2.0 * col), uContrast), 0.0, 1.0);",
        "  float l2 = dot(col, vec3(0.2126, 0.7152, 0.0722));",
        "  col = clamp(mix(vec3(l2), col, uSaturation), 0.0, 1.0);",
        "  vec2 vc = centered * vec2(1.12, 1.0);",
        // Lens falloff: grows with the fourth power of the distance from center, so it is only felt in the corners
        "  float vr = clamp(dot(vc, vc) * 1.85, 0.0, 1.0);",
        "  float vig = 1.0 - vr * vr * uVignette;",
        "  col *= vig;",
        "  col = srgbEncode(max(col, vec3(0.0)));",
        "  float grainSeed = fract(uTime * 13.7) * 97.0;",
        // Sensor noise: fine luminance noise with a slight two-pixel clump (demosaicing spreads it), about four
        // times stronger in the shadows than the highlights, plus a little chroma noise in the shadows
        "  vec2 gp = gl_FragCoord.xy + grainSeed;",
        "  float fine = hash12(gp) - 0.5;",
        "  float clump = hash12(floor(gl_FragCoord.xy * 0.5) + grainSeed * 1.7) - 0.5;",
        "  float lumaN = (0.7 * fine + 0.45 * clump) * uGrain * (1.6 - 1.25 * l2);",
        "  vec3 chromaN = (vec3(hash12(gp + 17.1), hash12(gp + 41.3), hash12(gp + 73.9)) - 0.5) * uGrain * 0.25 * (1.0 - l2);",
        "  col = clamp(col + vec3(lumaN) + chromaN, 0.0, 1.0);",
        // Output dither: triangular noise of +-1 code value before the 8-bit write, independent of the grain, so
        // dark smooth gradients (the car door) never step into visible bands even with the grain turned down
        "  float dith = hash12(gl_FragCoord.xy + 71.7 + grainSeed) + hash12(gl_FragCoord.xy + 213.1 + grainSeed) - 1.0;",
        "  col = clamp(col + vec3(dith / 255.0), 0.0, 1.0);",
        "  gl_FragColor = vec4(col, 1.0);",
        "}"
      ].join("\n")
    };
  }

  function createCameraOpticsPipeline(opts) {
    const o = opts || {};
    const THREE = o.THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    const renderer = o.renderer;
    const scene = o.scene;
    const camera = o.camera;
    const presetCfg = getPreset(o.preset);
    const ov = o.overrides || {};

    if (!THREE || !renderer || !scene || !camera) return null;
    if (!THREE.EffectComposer || !THREE.RenderPass || !THREE.ShaderPass) return null;

    const AA = (typeof globalThis !== "undefined" && globalThis.EPIPHANY_AA) ? globalThis.EPIPHANY_AA : null;
    const pcssInstalled = installPcssContactShadows(THREE);
    if (AA && typeof AA.installSpecularAA === "function") {
      AA.installSpecularAA(THREE);
    }
    const pbrLib = resolvePbrShaders();
    let pbrRig = null;
    if (o.universalPbr !== false && pbrLib && typeof pbrLib.createScenePbrRig === "function") {
      pbrRig = pbrLib.createScenePbrRig({
        THREE: THREE,
        renderer: renderer,
        scene: scene,
        preset: presetCfg.name
      });
      if (pbrRig) {
        if (!scene.userData) scene.userData = {};
        scene.userData.__epiphanyPbrRig = pbrRig;
        renderer.__epiphanyActivePbrRig = pbrRig;
        pbrRig.enrichRoot(scene);
      }
    }

    const isGL2 = !!(renderer.capabilities && renderer.capabilities.isWebGL2);
    const hasHalfFloatMsaa = isGL2 && !!(
      renderer.extensions &&
      (renderer.extensions.get("EXT_color_buffer_float") || renderer.extensions.get("EXT_color_buffer_half_float"))
    );
    const rtType = hasHalfFloatMsaa ? THREE.HalfFloatType : THREE.UnsignedByteType;
    const maxDpr = typeof o.maxPixelRatio === "number" ? o.maxPixelRatio : 2;
    let pr = AA && typeof AA.resolvePixelRatio === "function"
      ? AA.resolvePixelRatio({ pixelRatio: o.pixelRatio, maxPixelRatio: maxDpr })
      : (typeof o.pixelRatio === "number"
        ? o.pixelRatio
        : Math.min((typeof window !== "undefined" ? window.devicePixelRatio : 1) || 1, maxDpr));

    let viewW = Math.max(1, Math.round(o.width || (typeof window !== "undefined" ? window.innerWidth : 1280)));
    let viewH = Math.max(1, Math.round(o.height || (typeof window !== "undefined" ? window.innerHeight : 720)));
    let rtW = Math.max(1, Math.floor(viewW * pr));
    let rtH = Math.max(1, Math.floor(viewH * pr));
    let depthW = Math.max(1, Math.floor(rtW * 0.5));
    let depthH = Math.max(1, Math.floor(rtH * 0.5));

    const targetMsaa = AA && typeof AA.probeMaxMsaaSamples === "function"
      ? AA.probeMaxMsaaSamples(renderer, isGL2)
      : (isGL2 ? 4 : 0);

    const msaaTargetOpts = {
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      format: THREE.RGBAFormat,
      type: rtType,
      samples: targetMsaa
    };
    if (typeof THREE.NoColorSpace !== "undefined") {
      msaaTargetOpts.colorSpace = THREE.NoColorSpace;
    } else if (typeof THREE.LinearEncoding !== "undefined") {
      msaaTargetOpts.encoding = THREE.LinearEncoding;
    }

    let msaaSamples = 0;
    let composerTarget;
    const threeRev = Number(THREE.REVISION) || 0;
    if (isGL2 && threeRev >= 138) {
      composerTarget = new THREE.WebGLRenderTarget(rtW, rtH, msaaTargetOpts);
      composerTarget.samples = targetMsaa;
      msaaSamples = targetMsaa;
    } else if (isGL2 && THREE.WebGLMultisampleRenderTarget) {
      composerTarget = new THREE.WebGLMultisampleRenderTarget(rtW, rtH, msaaTargetOpts);
      composerTarget.samples = targetMsaa;
      msaaSamples = targetMsaa;
    } else if (isGL2) {
      composerTarget = new THREE.WebGLRenderTarget(rtW, rtH, msaaTargetOpts);
      composerTarget.samples = targetMsaa;
      msaaSamples = targetMsaa;
    } else {
      composerTarget = new THREE.WebGLRenderTarget(rtW, rtH, msaaTargetOpts);
      msaaSamples = 0;
    }

    const composer = new THREE.EffectComposer(renderer, composerTarget);
    // Keep true hardware MSAA on renderTarget1 (readBuffer for RenderPass) and 0x on renderTarget2
    if (composer.renderTarget2 && composer.renderTarget2 !== composerTarget) {
      composer.renderTarget2.samples = 0;
    }
    composer.readBuffer = composerTarget;
    composer.writeBuffer = composer.renderTarget2;
    composer.setPixelRatio(pr);
    composer.setSize(viewW, viewH);

    // Half-resolution real linear depth pre-pass target (WebGL2 DepthTexture)
    let depthTarget = null;
    let depthTexture = null;
    let depthOverrideMaterial = null;
    const supportsDepthTexture = isGL2 && typeof THREE.DepthTexture === "function";
    if (supportsDepthTexture) {
      depthTexture = new THREE.DepthTexture(depthW, depthH);
      depthTexture.format = THREE.DepthFormat;
      depthTexture.type = THREE.FloatType;
      depthTexture.minFilter = THREE.NearestFilter;
      depthTexture.magFilter = THREE.NearestFilter;
      depthTexture.generateMipmaps = false;

      depthTarget = new THREE.WebGLRenderTarget(depthW, depthH, {
        minFilter: THREE.NearestFilter,
        magFilter: THREE.NearestFilter,
        format: THREE.RGBAFormat,
        depthBuffer: true,
        stencilBuffer: false,
        depthTexture: depthTexture
      });

      depthOverrideMaterial = new THREE.MeshBasicMaterial({
        colorWrite: false,
        depthWrite: true,
        depthTest: true
      });
    }

    const renderPass = new THREE.RenderPass(scene, camera);
    composer.addPass(renderPass);

    // Pass 1: Real Depth-Based Half-Res Raw SSAO + Separable Bilateral Denoise + Full-Res Composite
    const ssaoCfg = Object.assign({}, presetCfg.ssao, ov.ssao || {});
    let ssaoAoTargetA = null;
    let ssaoAoTargetB = null;
    let ssaoQuadGeo = null;
    let ssaoQuadCam = null;
    let ssaoQuadScene = null;
    let ssaoRawMat = null;
    let ssaoBlurMat = null;
    let ssaoQuadMesh = null;
    const supportsBilateralSsao = !!(
      supportsDepthTexture &&
      typeof THREE.ShaderMaterial === "function" &&
      typeof THREE.Scene === "function" &&
      typeof THREE.OrthographicCamera === "function" &&
      typeof THREE.PlaneGeometry === "function" &&
      typeof THREE.Mesh === "function"
    );
    if (supportsBilateralSsao) {
      const aoTargetOpts = {
        minFilter: THREE.LinearFilter,
        magFilter: THREE.LinearFilter,
        format: THREE.RGBAFormat,
        type: THREE.UnsignedByteType,
        depthBuffer: false,
        stencilBuffer: false
      };
      ssaoAoTargetA = new THREE.WebGLRenderTarget(depthW, depthH, aoTargetOpts);
      ssaoAoTargetB = new THREE.WebGLRenderTarget(depthW, depthH, aoTargetOpts);
      ssaoQuadGeo = new THREE.PlaneGeometry(2, 2);
      ssaoQuadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
      if (ssaoQuadCam.position && ssaoQuadCam.position.set) {
        ssaoQuadCam.position.set(0, 0, 0.5);
      }
      ssaoQuadScene = new THREE.Scene();
      ssaoRawMat = new THREE.ShaderMaterial(createSsaoRawShader(THREE));
      ssaoRawMat.uniforms.tDepth.value = depthTexture;
      ssaoRawMat.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
      ssaoRawMat.uniforms.uStrength.value = ssaoCfg.strength;
      ssaoRawMat.uniforms.uRadius.value = ssaoCfg.radius;
      ssaoRawMat.uniforms.uBias.value = ssaoCfg.bias;
      ssaoRawMat.uniforms.uMaxDist.value = ssaoCfg.maxDist;
      ssaoRawMat.uniforms.uContactRadius.value = ssaoCfg.contactRadius || 0;
      ssaoRawMat.uniforms.uContactStrength.value = ssaoCfg.contactStrength || 0;
      ssaoBlurMat = new THREE.ShaderMaterial(createSsaoBilateralBlurShader(THREE));
      ssaoBlurMat.uniforms.tDepth.value = depthTexture;
      ssaoBlurMat.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
      ssaoQuadMesh = new THREE.Mesh(ssaoQuadGeo, ssaoRawMat);
      ssaoQuadMesh.frustumCulled = false;
      ssaoQuadScene.add(ssaoQuadMesh);
    }

    const ssaoPass = new THREE.ShaderPass(createSsaoShader(THREE));
    ssaoPass.enabled = !!(supportsDepthTexture && ssaoCfg.enabled);
    ssaoPass.uniforms.tDepth.value = depthTexture;
    ssaoPass.uniforms.tAo.value = ssaoAoTargetA ? ssaoAoTargetA.texture : null;
    ssaoPass.uniforms.uUseDenoisedAo.value = supportsBilateralSsao ? 1.0 : 0.0;
    ssaoPass.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
    ssaoPass.uniforms.uStrength.value = ssaoCfg.strength;
    ssaoPass.uniforms.uRadius.value = ssaoCfg.radius;
    ssaoPass.uniforms.uBias.value = ssaoCfg.bias;
    ssaoPass.uniforms.uMaxDist.value = ssaoCfg.maxDist;
    composer.addPass(ssaoPass);

    // Pass 2: Real-Time Raymarched Screen-Space Reflections (reuses existing half-res DepthTexture)
    const ssrCfg = Object.assign({}, presetCfg.ssr || {}, ov.ssr || {});
    const ssrPass = new THREE.ShaderPass(createSsrShader(THREE));
    ssrPass.enabled = !!(supportsDepthTexture && ssrCfg.enabled !== false);
    ssrPass.uniforms.tDepth.value = depthTexture;
    ssrPass.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);
    ssrPass.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
    ssrPass.uniforms.uStrength.value = typeof ssrCfg.strength === "number" ? ssrCfg.strength : 0.22;
    ssrPass.uniforms.uMaxSteps.value = typeof ssrCfg.maxSteps === "number" ? ssrCfg.maxSteps : 18;
    ssrPass.uniforms.uThickness.value = typeof ssrCfg.thickness === "number" ? ssrCfg.thickness : 0.16;
    ssrPass.uniforms.uMaxDist.value = typeof ssrCfg.maxDist === "number" ? ssrCfg.maxDist : 24.0;
    ssrPass.uniforms.uMaxRayDist.value = typeof ssrCfg.maxRayDist === "number" ? ssrCfg.maxRayDist : 6.0;
    composer.addPass(ssrPass);

    // Pass 3: Real Physical 35mm Circular Bokeh Depth-of-Field
    const dofCfg = Object.assign({}, presetCfg.dof, ov.dof || {});
    const dofPass = new THREE.ShaderPass(createBokehDofShader(THREE));
    dofPass.enabled = !!(supportsDepthTexture && dofCfg.enabled);
    dofPass.uniforms.tDepth.value = depthTexture;
    dofPass.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);
    dofPass.uniforms.uFocusDist.value = dofCfg.focusDistance;
    dofPass.uniforms.uApertureRange.value = dofCfg.apertureRange;
    dofPass.uniforms.uMaxBlur.value = dofCfg.maxBlur;
    dofPass.uniforms.uMaxRadiusPx.value = dofCfg.maxRadiusPx * pr;
    dofPass.uniforms.uNearScale.value = dofCfg.nearScale;
    composer.addPass(dofPass);

    // Autofocus: a 1x1 ping-pong pair fed from the depth pre-pass, so focus follows the crosshair without a readback
    let autoFocusOn = false;
    let autoFocusReset = true;
    let focusTargets = null;
    let autoFocusU = 0.5, autoFocusV = 0.5, autoFocusTau = 0.07;
    let focusPass = null;
    if (depthTexture) {
      const focusRtOpts = { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, format: THREE.RGBAFormat, type: THREE.HalfFloatType, depthBuffer: false, stencilBuffer: false };
      focusTargets = [new THREE.WebGLRenderTarget(1, 1, focusRtOpts), new THREE.WebGLRenderTarget(1, 1, focusRtOpts)];
      focusPass = new THREE.ShaderPass(createCenterFocusShader(THREE));
      focusPass.uniforms.tDepth.value = depthTexture;
      focusPass.uniforms.uTexelSize.value.set(1 / depthW, 1 / depthH);
    }

    // Pass 3: Selective Restrained HDR Bloom
    const bloomCfg = Object.assign({}, presetCfg.bloom, ov.bloom || {});
    let bloomPass = null;
    if (THREE.UnrealBloomPass) {
      bloomPass = new THREE.UnrealBloomPass(
        new THREE.Vector2(Math.max(1, Math.floor(viewW * 0.5)), Math.max(1, Math.floor(viewH * 0.5))),
        bloomCfg.strength,
        bloomCfg.radius,
        bloomCfg.threshold
      );
      bloomPass.enabled = !!bloomCfg.enabled;
      const hp = bloomPass.materialHighPassFilter;
      if (typeof bloomCfg.maxLuminance === "number" && hp && hp.fragmentShader) {
        // Scale each pixel down to maxLuminance before the high-pass, keeping its color
        hp.uniforms.uMaxLuminance = { value: bloomCfg.maxLuminance };
        hp.fragmentShader = hp.fragmentShader
          .replace("uniform float smoothWidth;", "uniform float smoothWidth;\nuniform float uMaxLuminance;")
          .replace(/vec4 texel = texture2D\(\s*tDiffuse,\s*vUv\s*\);/, "$&\ntexel.rgb *= min( 1.0, uMaxLuminance / max( luminance( texel.rgb ), 1e-4 ) );");
        hp.needsUpdate = true;
      }
      composer.addPass(bloomPass);
    }

    // Pass 4: Unified 35mm Filmic Grade & Sensor Pass
    const gradeCfg = Object.assign({}, presetCfg.grade, ov.grade || {});
    const gradePass = new THREE.ShaderPass(createDslrGradeShader(THREE));
    gradePass.uniforms.uExposure.value = gradeCfg.exposure;
    gradePass.uniforms.uContrast.value = gradeCfg.contrast;
    gradePass.uniforms.uSaturation.value = gradeCfg.saturation;
    gradePass.uniforms.uVignette.value = gradeCfg.vignette;
    gradePass.uniforms.uChroma.value = gradeCfg.chroma;
    gradePass.uniforms.uGrain.value = gradeCfg.grain;
    gradePass.uniforms.uWarmth.value = gradeCfg.warmth;
    gradePass.uniforms.uShadowTint.value.set(
      gradeCfg.shadowTint[0],
      gradeCfg.shadowTint[1],
      gradeCfg.shadowTint[2]
    );
    gradePass.uniforms.uHighlightTint.value.set(
      gradeCfg.highlightTint[0],
      gradeCfg.highlightTint[1],
      gradeCfg.highlightTint[2]
    );
    gradePass.renderToScreen = true;
    composer.addPass(gradePass);

    const aaController = (AA && typeof AA.attachToOpticsPipeline === "function")
      ? AA.attachToOpticsPipeline({
          THREE: THREE,
          renderer: renderer,
          scene: scene,
          camera: camera,
          composer: composer,
          renderPass: renderPass,
          gradePass: gradePass,
          depthTexture: depthTexture,
          msaaTarget: composerTarget,
          msaaSamples: msaaSamples,
          preset: presetCfg.name,
          width: viewW,
          height: viewH,
          pixelRatio: pr
        })
      : null;

    // Renderer must output linear HDR so DSLRGradePass performs the sole ACESFilmic + Linear->sRGB transform
    renderer.toneMapping = THREE.NoToneMapping;
    if (typeof THREE.LinearSRGBColorSpace !== "undefined" && "outputColorSpace" in renderer) {
      renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
    } else if (typeof THREE.LinearEncoding !== "undefined") {
      renderer.outputEncoding = THREE.LinearEncoding;
    }

    let currentFocusDist = dofCfg.focusDistance;
    let targetFocusDist = dofCfg.focusDistance;
    let currentAperture = dofCfg.apertureRange;
    let targetAperture = dofCfg.apertureRange;
    let currentSharpNear = 0;
    let targetSharpNear = 0;
    let disposed = false;
    const hiddenForDepth = [];
    const shownForDepth = [];
    const traverseStack = [];
    // Cached depth pre-pass lists: rebuilt on demand instead of walking the whole scene every frame
    const depthHideCandidates = [];
    const depthProxyCandidates = [];
    const DEPTH_LIST_REFRESH_FRAMES = 30;
    let depthListAge = DEPTH_LIST_REFRESH_FRAMES;
    let depthListChildCount = -1;

    let photoIblHandle = null;
    if (o.photoIbl !== false) {
      const iblOpts = (o.photoIbl && typeof o.photoIbl === "object") ? o.photoIbl : {};
      photoIblHandle = loadPhotographicIBL({
        THREE: THREE,
        renderer: renderer,
        scene: scene,
        preset: iblOpts.preset || o.iblPreset || presetCfg.name,
        url: iblOpts.url,
        format: iblOpts.format,
        hdrBoost: iblOpts.hdrBoost,
        hdrExposure: iblOpts.hdrExposure,
        maxRadiance: iblOpts.maxRadiance,
        fetch: iblOpts.fetch || o.fetch,
        Image: iblOpts.Image || o.Image,
        document: iblOpts.document || o.document,
        onReady: function () {
          if (disposed) return;
          if (
            typeof globalThis !== "undefined" &&
            (!globalThis.__epiphanyLookdev || globalThis.__epiphanyLookdev.preset === presetCfg.name)
          ) {
            syncDiagnostics();
          }
        }
      });
    }

    function updateCameraUniforms() {
      const near = camera.near || 0.05;
      const far = camera.far || 50.0;
      const fovRad = ((camera.fov || 56) * Math.PI) / 180;
      const tanHalfFov = Math.tan(fovRad * 0.5);
      const aspect = camera.aspect || (viewW / Math.max(1, viewH));

      ssaoPass.uniforms.uCameraNear.value = near;
      ssaoPass.uniforms.uCameraFar.value = far;
      ssaoPass.uniforms.uTanHalfFov.value = tanHalfFov;
      ssaoPass.uniforms.uAspect.value = aspect;

      if (ssaoRawMat && ssaoBlurMat) {
        ssaoRawMat.uniforms.uCameraNear.value = near;
        ssaoRawMat.uniforms.uCameraFar.value = far;
        ssaoRawMat.uniforms.uTanHalfFov.value = tanHalfFov;
        ssaoRawMat.uniforms.uAspect.value = aspect;
        ssaoRawMat.uniforms.uStrength.value = ssaoPass.uniforms.uStrength.value;
        ssaoRawMat.uniforms.uRadius.value = ssaoPass.uniforms.uRadius.value;
        ssaoRawMat.uniforms.uBias.value = ssaoPass.uniforms.uBias.value;
        ssaoRawMat.uniforms.uMaxDist.value = ssaoPass.uniforms.uMaxDist.value;

        ssaoBlurMat.uniforms.uCameraNear.value = near;
        ssaoBlurMat.uniforms.uCameraFar.value = far;
      }

      dofPass.uniforms.uCameraNear.value = near;
      dofPass.uniforms.uCameraFar.value = far;
      dofPass.uniforms.uFocusDist.value = currentFocusDist;
      dofPass.uniforms.uApertureRange.value = currentAperture;

      ssrPass.uniforms.uCameraNear.value = near;
      ssrPass.uniforms.uCameraFar.value = far;
      ssrPass.uniforms.uTanHalfFov.value = tanHalfFov;
      ssrPass.uniforms.uAspect.value = aspect;
      if (typeof camera.updateMatrixWorld === "function") {
        camera.updateMatrixWorld();
      }
      let upX = 0.0;
      let upY = 1.0;
      let upZ = 0.0;
      const mw = camera.matrixWorld && camera.matrixWorld.elements;
      if (mw && mw.length >= 10) {
        const ux = mw[1];
        const uy = mw[5];
        const uz = mw[9];
        const len = Math.hypot(ux, uy, uz);
        if (len > 1e-5) {
          upX = ux / len;
          upY = uy / len;
          upZ = uz / len;
        }
      }
      ssrPass.uniforms.uViewWorldUp.value.set(upX, upY, upZ);
    }

    // Collects every object the depth pre-pass treats specially. Hidden subtrees are walked too, so an object
    // that becomes visible between refreshes is already listed.
    //  - Non depth occluders (decals, ghosts, thin glass) and meshes covered by a depth proxy are hidden for the pass.
    //  - Depth proxies (userData.depthProxy) are position-only stand-ins that are shown only for the pass.
    function rebuildDepthPrePassLists() {
      depthHideCandidates.length = 0;
      depthProxyCandidates.length = 0;
      traverseStack.length = 0;
      for (let i = 0; i < scene.children.length; i++) {
        traverseStack.push(scene.children[i]);
      }
      while (traverseStack.length > 0) {
        const obj = traverseStack.pop();
        if (!obj) continue;
        const ud = obj.userData;
        if (ud && ud.depthProxy === true) {
          depthProxyCandidates.push(obj);
        } else if ((ud && ud.hasDepthProxy === true) || isNonDepthOccluder(obj)) {
          depthHideCandidates.push(obj);
        }
        const kids = obj.children;
        if (kids && kids.length > 0) {
          for (let c = 0; c < kids.length; c++) {
            traverseStack.push(kids[c]);
          }
        }
      }
      depthListAge = 0;
      depthListChildCount = scene.children.length;
      if (scene.userData) scene.userData.__depthPrePassDirty = false;
    }

    function renderDepthPrePass() {
      if (!depthTarget || !depthOverrideMaterial) return;
      if (!ssaoPass.enabled && !ssrPass.enabled && !dofPass.enabled) return;

      hiddenForDepth.length = 0;
      shownForDepth.length = 0;
      if (Array.isArray(scene.children)) {
        // Scenes set scene.userData.__depthPrePassDirty after they add, remove or re-skin objects. A periodic
        // refresh covers every other change.
        depthListAge++;
        if (
          depthListAge >= DEPTH_LIST_REFRESH_FRAMES ||
          depthListChildCount !== scene.children.length ||
          (scene.userData && scene.userData.__depthPrePassDirty === true)
        ) {
          rebuildDepthPrePassLists();
        }
        for (let i = 0; i < depthHideCandidates.length; i++) {
          const obj = depthHideCandidates[i];
          // Re-test each frame: a listed ghost part that turned solid must write depth again at once
          if (obj.visible && ((obj.userData && obj.userData.hasDepthProxy === true) || isNonDepthOccluder(obj))) {
            obj.visible = false;
            hiddenForDepth.push(obj);
          }
        }
        for (let i = 0; i < depthProxyCandidates.length; i++) {
          const obj = depthProxyCandidates[i];
          if (!obj.visible && obj.userData && obj.userData.depthProxy === true) {
            obj.visible = true;
            shownForDepth.push(obj);
          }
        }
      } else if (typeof scene.traverse === "function") {
        scene.traverse(function (obj) {
          if (obj.visible && isNonDepthOccluder(obj)) {
            obj.visible = false;
            hiddenForDepth.push(obj);
          }
        });
      }

      const prevShadow = renderer.shadowMap ? renderer.shadowMap.enabled : false;
      const prevSortObjects = renderer.sortObjects;
      const prevBg = scene.background;
      const prevFog = scene.fog;
      const prevOverride = scene.overrideMaterial;
      const prevAutoClear = renderer.autoClear;
      const prevTarget = renderer.getRenderTarget();

      if (renderer.shadowMap) renderer.shadowMap.enabled = false;
      renderer.sortObjects = false;
      scene.background = null;
      scene.fog = null;
      scene.overrideMaterial = depthOverrideMaterial;
      renderer.autoClear = true;

      renderer.setRenderTarget(depthTarget);
      renderer.clear(false, true, false);
      renderer.render(scene, camera);

      scene.overrideMaterial = prevOverride;
      scene.background = prevBg;
      scene.fog = prevFog;
      if (renderer.shadowMap) renderer.shadowMap.enabled = prevShadow;
      renderer.sortObjects = prevSortObjects;
      renderer.autoClear = prevAutoClear;
      renderer.setRenderTarget(prevTarget);

      for (let i = 0; i < hiddenForDepth.length; i++) {
        hiddenForDepth[i].visible = true;
      }
      hiddenForDepth.length = 0;
      for (let i = 0; i < shownForDepth.length; i++) {
        shownForDepth[i].visible = false;
      }
      shownForDepth.length = 0;
    }

    function renderBilateralSsaoPass() {
      if (!supportsBilateralSsao || !ssaoPass.enabled) return;
      if (!ssaoAoTargetA || !ssaoAoTargetB || !ssaoRawMat || !ssaoBlurMat || !ssaoQuadMesh) return;

      const prevShadow = renderer.shadowMap ? renderer.shadowMap.enabled : false;
      const prevAutoClear = renderer.autoClear;
      const prevTarget = renderer.getRenderTarget();

      if (renderer.shadowMap) renderer.shadowMap.enabled = false;
      renderer.autoClear = false;

      // Step 1: Half-res texel-snapped Raw SSAO -> ssaoAoTargetA
      ssaoQuadMesh.material = ssaoRawMat;
      renderer.setRenderTarget(ssaoAoTargetA);
      renderer.render(ssaoQuadScene, ssaoQuadCam);

      // Step 2: Horizontal plane-aware edge-preserving bilateral denoise (A -> B)
      ssaoQuadMesh.material = ssaoBlurMat;
      ssaoBlurMat.uniforms.tAo.value = ssaoAoTargetA.texture;
      ssaoBlurMat.uniforms.uDirection.value.set(1 / depthW, 0);
      renderer.setRenderTarget(ssaoAoTargetB);
      renderer.render(ssaoQuadScene, ssaoQuadCam);

      // Step 3: Vertical plane-aware edge-preserving bilateral denoise (B -> A)
      ssaoBlurMat.uniforms.tAo.value = ssaoAoTargetB.texture;
      ssaoBlurMat.uniforms.uDirection.value.set(0, 1 / depthH);
      renderer.setRenderTarget(ssaoAoTargetA);
      renderer.render(ssaoQuadScene, ssaoQuadCam);

      ssaoPass.uniforms.tAo.value = ssaoAoTargetA.texture;

      if (renderer.shadowMap) renderer.shadowMap.enabled = prevShadow;
      renderer.autoClear = prevAutoClear;
      renderer.setRenderTarget(prevTarget);
    }

    function getStatus() {
      const aaStatus = aaController ? aaController.getStatus() : null;
      return {
        preset: presetCfg.name,
        msaaSamples: msaaSamples,
        specularAAInstalled: aaStatus ? aaStatus.specularAAInstalled : false,
        postAAMode: aaStatus ? aaStatus.postAAMode : "none",
        taaEnabled: aaStatus ? aaStatus.taaEnabled : false,
        maxAnisotropy: aaStatus ? aaStatus.maxAnisotropy : 8,
        ssaoEnabled: !!ssaoPass.enabled,
        ssaoBilateralReady: !!supportsBilateralSsao,
        ssrEnabled: !!ssrPass.enabled,
        pcssInstalled: !!pcssInstalled,
        dofEnabled: !!dofPass.enabled,
        autoFocus: !!(autoFocusOn && focusTargets && dofPass.enabled),
        closeFocusBlur: dofPass.uniforms.uCloseFocus.value > 0.5,
        sharpNear: dofPass.uniforms.uSharpNear.value,
        bloomEnabled: !!(bloomPass && bloomPass.enabled),
        depthReady: !!depthTarget,
        photoIblLoaded: !!(photoIblHandle && photoIblHandle.isLoaded()),
        trueHdrIbl: !!(photoIblHandle && photoIblHandle.trueHdrIbl),
        iblEvRange: photoIblHandle ? photoIblHandle.iblEvRange : 0.0,
        iblPreset: photoIblHandle ? photoIblHandle.preset : presetCfg.name,
        focusDistance: Number(currentFocusDist.toFixed(3)),
        apertureRange: Number(currentAperture.toFixed(3)),
        exposure: Number(gradePass.uniforms.uExposure.value.toFixed(3)),
        vignette: Number(gradePass.uniforms.uVignette.value.toFixed(3)),
        chroma: Number(gradePass.uniforms.uChroma.value.toFixed(5)),
        grain: Number(gradePass.uniforms.uGrain.value.toFixed(4)),
        universalPbr: pbrRig ? pbrRig.getStatus() : null
      };
    }

    function syncDiagnostics() {
      if (typeof globalThis !== "undefined") {
        globalThis.__epiphanyLookdev = getStatus();
      }
    }

    function setFocus(dist, aperture) {
      if (typeof dist === "number" && isFinite(dist)) {
        targetFocusDist = clamp(dist, 0.28, 65.0);
      }
      if (typeof aperture === "number" && isFinite(aperture)) {
        targetAperture = clamp(aperture, 0.35, 6.0);
      }
    }

    // Meters from the eye that always stay in focus (0 turns it off); eased like the focus distance.
    function setSharpRange(meters) {
      targetSharpNear = typeof meters === "number" && isFinite(meters) ? clamp(meters, 0, 4) : 0;
    }

    function setFocusImmediate(dist, aperture) {
      setFocus(dist, aperture);
      currentFocusDist = targetFocusDist;
      currentAperture = targetAperture;
      currentSharpNear = targetSharpNear;
      dofPass.uniforms.uSharpNear.value = currentSharpNear;
      dofPass.uniforms.uFocusDist.value = currentFocusDist;
      dofPass.uniforms.uApertureRange.value = currentAperture;
      syncDiagnostics();
    }

    function renderCenterFocusPass(dt) {
      const on = !!(autoFocusOn && focusTargets && dofPass.enabled);
      dofPass.uniforms.uAutoFocus.value = on ? 1.0 : 0.0;
      if (!on) {
        autoFocusReset = true;
        return;
      }
      const u = focusPass.uniforms;
      u.uCameraNear.value = camera.near || 0.05;
      u.uCameraFar.value = camera.far || 50.0;
      u.uFallbackDist.value = targetFocusDist;
      u.uSeedDiopter.value = 1.0 / Math.max(0.28, currentFocusDist);
      u.uReset.value = autoFocusReset ? 1.0 : 0.0;
      u.uFocusUv.value.set(autoFocusU, autoFocusV);
      // Default time constant 0.07 s: about 95% of a focus change lands within 0.2 s
      const stepDt = typeof dt === "number" && dt > 0 ? Math.min(dt, 0.1) : 0.016;
      u.uBlend.value = 1.0 - Math.exp(-stepDt / autoFocusTau);
      u.tPrev.value = focusTargets[0].texture;
      const prevTarget = renderer.getRenderTarget();
      focusPass.render(renderer, focusTargets[1], null);
      renderer.setRenderTarget(prevTarget);
      const t = focusTargets[0];
      focusTargets[0] = focusTargets[1];
      focusTargets[1] = t;
      dofPass.uniforms.tFocus.value = focusTargets[0].texture;
      autoFocusReset = false;
    }

    // Gameplay cameras turn this on: focus follows the surface under the crosshair, and setFocus then only sets
    // the aperture plus the distance used when the crosshair points at the sky
    // point: the screen spot to focus on, in UV (0..1, origin bottom left), default the center; tau: smoothing
    // time constant in seconds, default 0.07
    function setAutoFocus(enabled, point, tau) {
      autoFocusOn = !!enabled;
      autoFocusU = point ? clamp(point.x, 0.0, 1.0) : 0.5;
      autoFocusV = point ? clamp(point.y, 0.0, 1.0) : 0.5;
      autoFocusTau = typeof tau === "number" && tau > 0 ? tau : 0.07;
    }

    function updateAutoFocus(dt, nextTargetDist) {
      if (typeof nextTargetDist === "number" && isFinite(nextTargetDist)) {
        targetFocusDist = clamp(nextTargetDist, 0.28, 65.0);
      }
      const stepDt = typeof dt === "number" && dt > 0 ? Math.min(dt, 0.1) : 0.016;
      const alpha = 1.0 - Math.exp(-stepDt * 5.8);
      currentFocusDist += (targetFocusDist - currentFocusDist) * alpha;
      currentAperture += (targetAperture - currentAperture) * alpha;
      currentSharpNear += (targetSharpNear - currentSharpNear) * alpha;
      if (Math.abs(targetSharpNear - currentSharpNear) < 0.01) currentSharpNear = targetSharpNear;
      dofPass.uniforms.uSharpNear.value = currentSharpNear;
    }

    function setGradeParams(params) {
      if (!params) return;
      if (typeof params.exposure === "number") gradePass.uniforms.uExposure.value = params.exposure;
      if (typeof params.warmth === "number") gradePass.uniforms.uWarmth.value = params.warmth;
      if (typeof params.highlightHue === "number") gradePass.uniforms.uHighlightHue.value = params.highlightHue;
      if (typeof params.vignette === "number") gradePass.uniforms.uVignette.value = params.vignette;
      if (typeof params.chroma === "number") gradePass.uniforms.uChroma.value = params.chroma;
      if (typeof params.grain === "number") gradePass.uniforms.uGrain.value = params.grain;
      if (typeof params.contrast === "number") gradePass.uniforms.uContrast.value = params.contrast;
      if (typeof params.saturation === "number") gradePass.uniforms.uSaturation.value = params.saturation;
    }

    function setEnabled(flags) {
      if (!flags) return;
      if (typeof flags.ssao === "boolean") ssaoPass.enabled = !!(supportsDepthTexture && flags.ssao);
      if (typeof flags.ssr === "boolean") ssrPass.enabled = !!(supportsDepthTexture && flags.ssr);
      if (typeof flags.dof === "boolean") dofPass.enabled = !!(supportsDepthTexture && flags.dof);
      if (typeof flags.bloom === "boolean" && bloomPass) bloomPass.enabled = flags.bloom;
      syncDiagnostics();
    }

    // Quality controls for the frame-rate governor. renderScale multiplies the base pixel ratio; msaa sets the
    // scene target's sample count (0 to the hardware maximum); the pass flags can only turn off what the preset enabled.
    const basePr = pr;
    const basePasses = { ssao: ssaoPass.enabled, ssr: ssrPass.enabled, dof: dofPass.enabled, bloom: !!(bloomPass && bloomPass.enabled) };
    let renderScale = 1;
    let sceneMsaa = msaaSamples;
    function setQuality(q) {
      if (!q || disposed) return;
      if (typeof q.renderScale === "number" && isFinite(q.renderScale)) {
        const sc = Math.max(0.4, Math.min(1, q.renderScale));
        if (Math.abs(sc - renderScale) > 0.001) {
          renderScale = sc;
          pr = basePr * sc;
          composer.setPixelRatio(pr);
          setSize(viewW, viewH);
        }
      }
      if (typeof q.msaa === "number" && isFinite(q.msaa) && msaaSamples > 0) {
        const n = Math.max(0, Math.min(msaaSamples, Math.round(q.msaa)));
        if (n !== sceneMsaa) {
          sceneMsaa = n;
          composerTarget.samples = n;
          // Reallocated with the new sample count on next use
          composerTarget.dispose();
        }
      }
      const flags = {};
      for (const k in basePasses) {
        if (typeof q[k] === "boolean") flags[k] = basePasses[k] && q[k];
      }
      setEnabled(flags);
    }
    function getQuality() {
      return { renderScale: renderScale, pixelRatio: pr, msaa: sceneMsaa, ssao: ssaoPass.enabled, ssr: ssrPass.enabled, dof: dofPass.enabled, bloom: !!(bloomPass && bloomPass.enabled) };
    }

    function setSize(w, h) {
      if (disposed) return;
      viewW = Math.max(1, Math.round(w));
      viewH = Math.max(1, Math.round(h));
      rtW = Math.max(1, Math.floor(viewW * pr));
      rtH = Math.max(1, Math.floor(viewH * pr));
      depthW = Math.max(1, Math.floor(rtW * 0.5));
      depthH = Math.max(1, Math.floor(rtH * 0.5));

      composer.setSize(viewW, viewH);
      if (depthTarget) {
        depthTarget.setSize(depthW, depthH);
      }
      if (ssaoAoTargetA) {
        ssaoAoTargetA.setSize(depthW, depthH);
      }
      if (ssaoAoTargetB) {
        ssaoAoTargetB.setSize(depthW, depthH);
      }
      if (ssaoRawMat) {
        ssaoRawMat.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
      }
      if (ssaoBlurMat) {
        ssaoBlurMat.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
      }
      ssaoPass.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
      ssrPass.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);
      ssrPass.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
      dofPass.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);
      dofPass.uniforms.uMaxRadiusPx.value = dofCfg.maxRadiusPx * pr;
      if (focusPass) focusPass.uniforms.uTexelSize.value.set(1 / depthW, 1 / depthH);
      if (bloomPass && bloomPass.resolution) {
        bloomPass.resolution.set(Math.max(1, Math.floor(viewW * 0.5)), Math.max(1, Math.floor(viewH * 0.5)));
      }
      if (aaController) {
        aaController.setSize(viewW, viewH, pr);
      }
    }

    function render(dt, elapsed) {
      if (disposed) return;
      if (pbrRig) {
        pbrRig.syncIncremental(scene);
      }
      if (photoIblHandle && photoIblHandle.isLoaded() && photoIblHandle.texture) {
        if (scene.environment !== photoIblHandle.texture) {
          scene.environment = photoIblHandle.texture;
        }
      }
      if (typeof dt === "number") {
        updateAutoFocus(dt);
      }
      if (typeof elapsed === "number") {
        gradePass.uniforms.uTime.value = elapsed;
      }
      updateCameraUniforms();
      if (aaController) {
        aaController.beforeSceneRender(dt, elapsed);
      }
      const ranDepth = !!(depthTarget && depthOverrideMaterial && (ssaoPass.enabled || ssrPass.enabled || dofPass.enabled));
      renderDepthPrePass();
      renderCenterFocusPass(dt);
      renderBilateralSsaoPass();
      const prevMwAuto = scene.matrixWorldAutoUpdate;
      if (ranDepth && typeof prevMwAuto === "boolean") {
        scene.matrixWorldAutoUpdate = false;
      }
      try {
        if (aaController) {
          aaController.renderComposer(dt, elapsed);
        } else {
          composer.render(dt);
        }
      } finally {
        if (ranDepth && typeof prevMwAuto === "boolean") {
          scene.matrixWorldAutoUpdate = prevMwAuto;
        }
      }
      syncDiagnostics();
    }

    function dispose() {
      if (disposed) return;
      disposed = true;

      if (pbrRig) {
        pbrRig.dispose();
        if (scene && scene.userData && scene.userData.__epiphanyPbrRig === pbrRig) {
          delete scene.userData.__epiphanyPbrRig;
        }
        if (renderer && renderer.__epiphanyActivePbrRig === pbrRig) {
          delete renderer.__epiphanyActivePbrRig;
        }
        pbrRig = null;
      }

      if (aaController) {
        aaController.dispose();
      }

      if (photoIblHandle) {
        photoIblHandle.dispose();
        photoIblHandle = null;
      }

      if (depthOverrideMaterial) {
        depthOverrideMaterial.dispose();
        depthOverrideMaterial = null;
      }
      if (depthTarget) {
        depthTarget.dispose();
        depthTarget = null;
      }
      if (depthTexture) {
        depthTexture.dispose();
        depthTexture = null;
      }
      if (ssaoRawMat) {
        ssaoRawMat.dispose();
        ssaoRawMat = null;
      }
      if (ssaoBlurMat) {
        ssaoBlurMat.dispose();
        ssaoBlurMat = null;
      }
      if (ssaoQuadGeo) {
        ssaoQuadGeo.dispose();
        ssaoQuadGeo = null;
      }
      if (ssaoAoTargetA) {
        ssaoAoTargetA.dispose();
        ssaoAoTargetA = null;
      }
      if (ssaoAoTargetB) {
        ssaoAoTargetB.dispose();
        ssaoAoTargetB = null;
      }
      ssaoQuadMesh = null;
      ssaoQuadScene = null;
      ssaoQuadCam = null;
      if (ssaoPass && ssaoPass.material && ssaoPass.material.dispose) {
        ssaoPass.material.dispose();
      }
      if (ssrPass && ssrPass.material && ssrPass.material.dispose) {
        ssrPass.material.dispose();
      }
      if (dofPass && dofPass.material && dofPass.material.dispose) {
        dofPass.material.dispose();
      }
      if (focusTargets) {
        focusTargets[0].dispose();
        focusTargets[1].dispose();
        focusTargets = null;
      }
      if (focusPass && focusPass.material && focusPass.material.dispose) {
        focusPass.material.dispose();
        focusPass = null;
      }
      if (bloomPass) {
        if (bloomPass.dispose) bloomPass.dispose();
        if (bloomPass.basic && bloomPass.basic.dispose) bloomPass.basic.dispose();
        if (bloomPass.compositeMaterial && bloomPass.compositeMaterial.dispose) bloomPass.compositeMaterial.dispose();
        if (bloomPass.materialHighPassFilter && bloomPass.materialHighPassFilter.dispose) bloomPass.materialHighPassFilter.dispose();
        if (bloomPass.materialCopy && bloomPass.materialCopy.dispose) bloomPass.materialCopy.dispose();
        if (bloomPass.separableBlurMaterials) {
          for (let i = 0; i < bloomPass.separableBlurMaterials.length; i++) {
            const m = bloomPass.separableBlurMaterials[i];
            if (m && m.dispose) m.dispose();
          }
        }
        bloomPass = null;
      }
      if (gradePass && gradePass.material && gradePass.material.dispose) {
        gradePass.material.dispose();
      }
      if (composer.copyPass && composer.copyPass.material && composer.copyPass.material.dispose) {
        composer.copyPass.material.dispose();
      }
      if (composer.renderTarget1) composer.renderTarget1.dispose();
      if (composer.renderTarget2) composer.renderTarget2.dispose();
    }

    syncDiagnostics();

    return {
      preset: presetCfg.name,
      composer: composer,
      renderPass: renderPass,
      ssaoPass: ssaoPass,
      ssrPass: ssrPass,
      dofPass: dofPass,
      bloomPass: bloomPass,
      gradePass: gradePass,
      depthTarget: depthTarget,
      msaaSamples: msaaSamples,
      aa: aaController,
      photoIbl: photoIblHandle,
      pbrRig: pbrRig,
      render: render,
      setSize: setSize,
      setFocus: setFocus,
      setSharpRange: setSharpRange,
      setFocusImmediate: setFocusImmediate,
      setAutoFocus: setAutoFocus,
      // Close-focus blur scaling for stations and close-ups; off while walking
      setCloseFocusBlur: function (on) { dofPass.uniforms.uCloseFocus.value = on ? 1.0 : 0.0; },
      updateAutoFocus: updateAutoFocus,
      setGradeParams: setGradeParams,
      setEnabled: setEnabled,
      setQuality: setQuality,
      getQuality: getQuality,
      getStatus: getStatus,
      syncDiagnostics: syncDiagnostics,
      dispose: dispose
    };
  }

  function normalizeGeometryVertexColors(geometry, THREE) {
    if (!geometry || !geometry.attributes || !geometry.attributes.color) return false;
    const attr = geometry.attributes.color;
    if (!attr || !attr.array || attr.array instanceof Float32Array) return false;
    const T = THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    const count = attr.count || 0;
    const itemSize = attr.itemSize || 3;
    const dst = new Float32Array(count * itemSize);
    const isNormalized = !!attr.normalized;
    let rawScale = 1.0;
    if (!isNormalized) {
      if (attr.array instanceof Uint16Array) rawScale = 1.0 / 65535.0;
      else if (attr.array instanceof Uint8Array || attr.array instanceof Uint8ClampedArray) rawScale = 1.0 / 255.0;
    }
    for (let i = 0; i < count; i++) {
      const base = i * itemSize;
      if (typeof attr.getX === "function") {
        dst[base] = attr.getX(i) * rawScale;
        if (itemSize > 1) dst[base + 1] = attr.getY(i) * rawScale;
        if (itemSize > 2) dst[base + 2] = attr.getZ(i) * rawScale;
        if (itemSize > 3) dst[base + 3] = attr.getW(i) * rawScale;
      } else {
        for (let c = 0; c < itemSize; c++) {
          dst[base + c] = attr.array[base + c] * rawScale;
        }
      }
    }
    if (T && typeof T.BufferAttribute === "function") {
      geometry.setAttribute("color", new T.BufferAttribute(dst, itemSize, false));
    } else {
      attr.array = dst;
      attr.normalized = false;
      attr.needsUpdate = true;
    }
    return true;
  }

  async function loadHdrEquirectTexture(opts) {
    const o = opts || {};
    const THREE = o.THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    const renderer = o.renderer || null;
    const iblCfg = getIblPreset(o.preset || "garage");
    const url = typeof o.url === "string" && o.url.length > 0 ? o.url : iblCfg.url;
    const exposureScale = typeof o.hdrExposure === "number" && isFinite(o.hdrExposure) && o.hdrExposure > 0
      ? o.hdrExposure
      : (typeof iblCfg.hdrExposure === "number" ? iblCfg.hdrExposure : 1.0);
    const maxRadiance = typeof o.maxRadiance === "number" && isFinite(o.maxRadiance) && o.maxRadiance > 0
      ? o.maxRadiance
      : 24.0;
    const fetchImpl = o.fetch || (typeof fetch === "function" ? fetch : null);
    if (!THREE || !THREE.DataTexture || !fetchImpl) return null;

    const resp = await fetchImpl(url);
    if (!resp || !resp.ok) {
      throw new Error("Failed to fetch Radiance HDR: " + url);
    }
    const buf = await resp.arrayBuffer();
    const parsed = parseRadianceHdr(buf, {
      exposureScale: exposureScale,
      maxRadiance: maxRadiance
    });
    const tex = new THREE.DataTexture(parsed.data, parsed.width, parsed.height, THREE.RGBAFormat, THREE.FloatType);
    tex.mapping = THREE.EquirectangularReflectionMapping;
    const hasFloatLinear = !!(
      renderer &&
      renderer.extensions &&
      typeof renderer.extensions.get === "function" &&
      renderer.extensions.get("OES_texture_float_linear")
    );
    tex.minFilter = hasFloatLinear ? THREE.LinearFilter : THREE.NearestFilter;
    tex.magFilter = hasFloatLinear ? THREE.LinearFilter : THREE.NearestFilter;
    setTextureLinearColorSpace(THREE, tex);
    tex.generateMipmaps = false;
    tex.flipY = false;
    tex.needsUpdate = true;
    return {
      texture: tex,
      width: parsed.width,
      height: parsed.height,
      evRange: Number((parsed.evRange || 0).toFixed(1)),
      peakLuminance: Number((parsed.peakLuminance || 0).toFixed(2))
    };
  }

  function createDenoisePresentationMaterial(THREE, THREE_PT) {
    if (!THREE_PT || typeof THREE_PT.DenoiseMaterial !== "function") return null;
    const mat = new THREE_PT.DenoiseMaterial({
      sigma: 2.6,
      kSigma: 1.5,
      threshold: 0.13,
      opacity: 1.0
    });
    // Upgrade DenoiseMaterial fragment shader with perceptual edge-stopping & 3x3 outlier firefly clamping
    // so 16-64 spp progressive WebGL2 path tracing renders silky-clean with zero bright firefly speckles.
    mat.fragmentShader = [
      "uniform sampler2D map;",
      "uniform float sigma;",
      "uniform float threshold;",
      "uniform float kSigma;",
      "uniform float opacity;",
      "varying vec2 vUv;",
      "#define INV_SQRT_OF_2PI 0.39894228040143267793994605993439",
      "#define INV_PI 0.31830988618379067153776752674503",
      "float ptLuma( vec3 c ) { return dot( c, vec3( 0.2126, 0.7152, 0.0722 ) ); }",
      "vec3 ptPerceptual( vec3 c ) { return c / ( vec3( 1.0 ) + max( c, vec3( 0.0 ) ) ); }",
      "vec4 fetchFireflyClamped( sampler2D tex, vec2 uv, vec2 invSize ) {",
      "  vec4 c0 = texture2D( tex, uv );",
      "  c0.rgb = max( c0.rgb * c0.a, vec3( 0.0 ) );",
      "  vec3 n1 = max( texture2D( tex, uv + vec2(  invSize.x, 0.0 ) ).rgb, vec3( 0.0 ) );",
      "  vec3 n2 = max( texture2D( tex, uv + vec2( -invSize.x, 0.0 ) ).rgb, vec3( 0.0 ) );",
      "  vec3 n3 = max( texture2D( tex, uv + vec2( 0.0,  invSize.y ) ).rgb, vec3( 0.0 ) );",
      "  vec3 n4 = max( texture2D( tex, uv + vec2( 0.0, -invSize.y ) ).rgb, vec3( 0.0 ) );",
      "  vec3 nAvg = ( n1 + n2 + n3 + n4 ) * 0.25;",
      "  float l0 = ptLuma( c0.rgb );",
      "  float lN = max( ptLuma( nAvg ), 0.04 );",
      "  float lMax = max( max( ptLuma( n1 ), ptLuma( n2 ) ), max( ptLuma( n3 ), ptLuma( n4 ) ) );",
      "  float cap = max( lN * 3.2, lMax * 1.45 );",
      "  if ( l0 > cap && l0 > 0.35 ) {",
      "    c0.rgb *= ( cap / l0 );",
      "  }",
      "  return c0;",
      "}",
      "vec4 smartDeNoisePerceptual( sampler2D tex, vec2 uv, float sig, float kSig, float thresh ) {",
      "  float radius = clamp( round( kSig * sig ), 1.0, 5.0 );",
      "  float radQ = radius * radius;",
      "  float invSigmaQx2 = 0.5 / max( sig * sig, 0.001 );",
      "  float invSigmaQx2PI = INV_PI * invSigmaQx2;",
      "  float invThresholdSqx2 = 0.5 / max( thresh * thresh, 0.0001 );",
      "  float invThresholdSqrt2PI = INV_SQRT_OF_2PI / max( thresh, 0.01 );",
      "  vec2 size = vec2( textureSize( tex, 0 ) );",
      "  vec2 invSize = 1.0 / max( size, vec2( 1.0 ) );",
      "  vec4 centrPx = fetchFireflyClamped( tex, uv, invSize );",
      "  vec3 centrP = ptPerceptual( centrPx.rgb );",
      "  float zBuff = 0.0;",
      "  vec4 aBuff = vec4( 0.0 );",
      "  vec2 d;",
      "  for ( d.x = -radius; d.x <= radius; d.x++ ) {",
      "    float pt = sqrt( max( 0.0, radQ - d.x * d.x ) );",
      "    for ( d.y = -pt; d.y <= pt; d.y++ ) {",
      "      float blurFactor = exp( -dot( d, d ) * invSigmaQx2 ) * invSigmaQx2PI;",
      "      vec4 walkPx = fetchFireflyClamped( tex, uv + d * invSize, invSize );",
      "      vec3 dC = ptPerceptual( walkPx.rgb ) - centrP;",
      "      float deltaFactor = exp( -dot( dC, dC ) * invThresholdSqx2 ) * invThresholdSqrt2PI * blurFactor;",
      "      zBuff += deltaFactor;",
      "      aBuff += deltaFactor * walkPx;",
      "    }",
      "  }",
      "  return zBuff > 1e-6 ? ( aBuff / zBuff ) : centrPx;",
      "}",
      "void main() {",
      "  gl_FragColor = smartDeNoisePerceptual( map, vUv, sigma, kSigma, threshold );",
      "  #include <tonemapping_fragment>",
      "  #include <colorspace_fragment>",
      "  #include <premultiplied_alpha_fragment>",
      "  gl_FragColor.a *= opacity;",
      "}"
    ].join("\n");
    mat.needsUpdate = true;
    return mat;
  }

  // three-gpu-pathtracer copies each unique texture (image source and color space) into one 2D texture array whose
  // layers all have one size. Browsers (ANGLE) refuse a single allocation over 1 GiB, and the path-traced frame then
  // comes out black, so the layer size shrinks to keep the array within this budget (8-bit RGBA, no mipmaps).
  // Vendor patch (three-gpu-pathtracer 0.0.28, PhysicalPathTracingMaterial): cap each path sample's radiance
  // before it is averaged into the pixel. Without it, a thin edge that catches a lamp or chrome highlight averages
  // samples far above display white, so the pixel clips and the edge stair-steps however many samples run
  // (blind round 3, T18). The cap scales by the brightest channel, keeping hue. At 8 the tone curve already shows
  // 254 of 255, so fully covered highlights (the bulb, a sun patch) look the same; only partial coverage changes.
  const PT_SAMPLE_CLAMP = 8.0;
  const PT_SAMPLE_CLAMP_ANCHOR = /(\n[ \t]*)gl_FragColor\.a \*= opacity;(\s*#if DEBUG_MODE == 1)/;
  function patchPathTracerSampleClamp(src) {
    if (typeof src !== "string" || src.indexOf("EPI_SAMPLE_CLAMP") !== -1 || !PT_SAMPLE_CLAMP_ANCHOR.test(src)) return null;
    return src.replace(PT_SAMPLE_CLAMP_ANCHOR, function (m, indent, tail) {
      return indent + "#ifdef EPI_SAMPLE_CLAMP" +
        indent + "{ float epiPeak = max( max( gl_FragColor.r, gl_FragColor.g ), gl_FragColor.b );" +
        indent + "  if ( epiPeak > EPI_SAMPLE_CLAMP ) gl_FragColor.rgb *= EPI_SAMPLE_CLAMP / epiPeak; }" +
        indent + "#endif" +
        indent + "gl_FragColor.a *= opacity;" + tail;
    });
  }
  function applyPathTracerSampleClamp(pt) {
    const mat = pt && pt._pathTracer && pt._pathTracer.material;
    if (!mat || typeof mat.fragmentShader !== "string") return false;
    const patched = patchPathTracerSampleClamp(mat.fragmentShader);
    if (!patched) return mat.fragmentShader.indexOf("EPI_SAMPLE_CLAMP") !== -1;
    mat.fragmentShader = patched;
    mat.defines = Object.assign({}, mat.defines, { EPI_SAMPLE_CLAMP: PT_SAMPLE_CLAMP.toFixed(1) });
    mat.needsUpdate = true;
    return true;
  }

  const PT_TEXTURE_ARRAY_BUDGET_BYTES = 768 * 1048576;
  function ptTextureLayerSize(layers, budgetBytes) {
    const fit = Math.sqrt((budgetBytes || PT_TEXTURE_ARRAY_BUDGET_BYTES) / (4 * Math.max(1, layers)));
    return Math.max(32, Math.min(1024, Math.floor(fit / 32) * 32));
  }
  // The layers the path tracer will allocate for this scene, counted with the library's own key.
  function countPathTracerTextureLayers(scene) {
    const keys = new Set();
    scene.traverseVisible(function (obj) {
      if (!obj.isMesh || !obj.material) return;
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (let i = 0; i < mats.length; i++) {
        const m = mats[i];
        if (!m) continue;
        for (const k in m) {
          const v = m[k];
          if (v && v.isTexture) keys.add((v.source ? v.source.uuid : v.uuid) + ":" + v.colorSpace);
        }
      }
    });
    return keys.size;
  }

  function configureMaterialForPathTracing(THREE, mat) {
    if (!THREE || !mat) return null;
    // A material may carry its own path-traced stand-in (for example car paint without the micro-swirl clear-coat
    // normal map, which the path tracer samples unfiltered and turns into speckle). Cloned, since the clone is disposed.
    if (mat.userData && mat.userData.pathTracerMaterial) return mat.userData.pathTracerMaterial.clone();
    const nm = (mat.name || "").toLowerCase();

    if (nm.indexOf("borosilicate_inner") !== -1) {
      return new THREE.MeshPhysicalMaterial({
        name: mat.name,
        color: 0xffffff,
        transmission: 0.99,
        ior: 1.52,
        roughness: 0.008,
        metalness: 0.0,
        thickness: 0.004,
        attenuationColor: new THREE.Color(0xf6fff8),
        attenuationDistance: 0.8,
        side: THREE.FrontSide
      });
    }
    if (nm.indexOf("borosilicate") !== -1 || nm.indexOf("acrylic_tube") !== -1) {
      return new THREE.MeshPhysicalMaterial({
        name: mat.name,
        color: 0xffffff,
        transmission: 0.98,
        ior: 1.52,
        roughness: 0.012,
        metalness: 0.0,
        thickness: 0.008,
        attenuationColor: new THREE.Color(0xf4fff7),
        attenuationDistance: 0.65,
        side: THREE.FrontSide
      });
    }
    if (nm.indexOf("dyno_fluid") !== -1) {
      return new THREE.MeshPhysicalMaterial({
        name: mat.name,
        color: 0xffffff,
        transmission: 0.92,
        ior: 1.38,
        roughness: 0.018,
        metalness: 0.0,
        thickness: 0.056,
        attenuationColor: new THREE.Color(0x16c832),
        attenuationDistance: 0.036,
        side: THREE.FrontSide
      });
    }
    if (nm.indexOf("dyno_meniscus") !== -1) {
      return new THREE.MeshPhysicalMaterial({
        name: mat.name,
        color: 0xffffff,
        transmission: 0.94,
        ior: 1.38,
        roughness: 0.014,
        metalness: 0.0,
        thickness: 0.012,
        attenuationColor: new THREE.Color(0x38f050),
        attenuationDistance: 0.055,
        side: THREE.FrontSide
      });
    }
    if (nm.indexOf("gauge_glass") !== -1) {
      return new THREE.MeshPhysicalMaterial({
        name: mat.name,
        color: 0xffffff,
        transmission: 0.97,
        ior: 1.50,
        roughness: 0.012,
        metalness: 0.0,
        thickness: 0.003,
        side: THREE.FrontSide
      });
    }
    if (nm.indexOf("moonlight_glass") !== -1) {
      return new THREE.MeshPhysicalMaterial({
        name: mat.name,
        color: 0xdce8f8,
        transmission: 0.85,
        ior: 1.50,
        roughness: 0.14,
        metalness: 0.0,
        thickness: 0.005
      });
    }
    if (nm.indexOf("desk_lamp_arm_01_light") !== -1 || nm.indexOf("edison_bulb") !== -1) {
      const cloned = mat.clone();
      cloned.emissive = new THREE.Color(0xffd088);
      cloned.emissiveIntensity = 5.0;
      return cloned;
    }
    if (nm.indexOf("shop_tube") !== -1) {
      const cloned = mat.clone();
      cloned.emissive = new THREE.Color(0xfff1dc);
      cloned.emissiveIntensity = 6.0;
      return cloned;
    }
    if (nm.indexOf("pvc_curtain") !== -1) {
      return new THREE.MeshPhysicalMaterial({
        name: mat.name,
        color: new THREE.Color(0xdce6ee),
        transmission: 0.68,
        ior: 1.54,
        roughness: 0.18,
        metalness: 0.0,
        thickness: 0.008,
        attenuationColor: new THREE.Color(0xc8d8e4),
        attenuationDistance: 0.35,
        transparent: false,
        opacity: 1.0,
        depthWrite: true,
        side: THREE.DoubleSide
      });
    }
    if (nm.indexOf("glass_cnc_window") !== -1) {
      return new THREE.MeshPhysicalMaterial({
        name: mat.name,
        color: new THREE.Color(0xeef6fa),
        transmission: 0.92,
        ior: 1.52,
        roughness: 0.08,
        metalness: 0.0,
        thickness: 0.008,
        attenuationColor: new THREE.Color(0xd8ebf2),
        attenuationDistance: 0.8,
        transparent: false,
        opacity: 1.0,
        depthWrite: true,
        side: THREE.DoubleSide
      });
    }
    if (nm.indexOf("pickup_headlightglass") !== -1) {
      return new THREE.MeshPhysicalMaterial({
        name: mat.name,
        color: new THREE.Color(0xf4f7fb),
        transmission: 0.86,
        ior: 1.50,
        roughness: 0.04,
        metalness: 0.0,
        thickness: 0.008,
        transparent: false,
        opacity: 1.0,
        depthWrite: true
      });
    }
    if (nm.indexOf("pickup_glass") !== -1) {
      return new THREE.MeshPhysicalMaterial({
        name: mat.name,
        color: new THREE.Color(0x16222c),
        transmission: 0.44,
        ior: 1.52,
        roughness: 0.04,
        metalness: 0.0,
        thickness: 0.006,
        transparent: false,
        opacity: 1.0,
        depthWrite: true
      });
    }
    if (nm.indexOf("glass_polycarb") !== -1) {
      return new THREE.MeshPhysicalMaterial({
        name: mat.name,
        color: new THREE.Color(0xeef4f8),
        transmission: 0.88,
        ior: 1.58,
        roughness: 0.10,
        metalness: 0.0,
        thickness: 0.006,
        transparent: false,
        opacity: 1.0,
        depthWrite: true,
        side: THREE.DoubleSide
      });
    }
    if (nm.indexOf("glass_dock_frosted") !== -1 && typeof mat.clone === "function") {
      const cloned = mat.clone();
      cloned.color = new THREE.Color(0xc6d8ea);
      cloned.emissive = new THREE.Color(0xc6d8ea);
      cloned.emissiveIntensity = 0.58;
      cloned.roughness = 0.38;
      return cloned;
    }
    if (nm.indexOf("wash_chamber_light") !== -1 && typeof mat.clone === "function") {
      const cloned = mat.clone();
      cloned.emissive = new THREE.Color(0xd8eeff);
      cloned.emissiveIntensity = 3.6;
      return cloned;
    }
    if (nm.indexOf("led_worklight") !== -1 && typeof mat.clone === "function") {
      const cloned = mat.clone();
      cloned.emissive = new THREE.Color(0xfff2dc);
      cloned.emissiveIntensity = 4.5;
      return cloned;
    }
    if (nm.indexOf("factory_led_fixture") !== -1 && typeof mat.clone === "function") {
      const cloned = mat.clone();
      cloned.emissive = new THREE.Color(0xfff4e0);
      cloned.emissiveIntensity = 5.2;
      return cloned;
    }
    if (nm.indexOf("factory_part_stage") !== -1 && typeof mat.clone === "function") {
      const cloned = mat.clone();
      cloned.vertexColors = false;
      cloned.color = new THREE.Color(nm.indexOf("stage0") !== -1 ? 0xcfd5dd : 0xdce2e9);
      cloned.roughnessMap = null;
      cloned.roughness = nm.indexOf("stage0") !== -1 ? 0.34 : 0.24;
      cloned.metalness = nm.indexOf("stage0") !== -1 ? 0.80 : 0.86;
      return cloned;
    }
    if (nm.indexOf("boardroom_pendant_diffuser") !== -1 && THREE.MeshStandardMaterial) {
      return new THREE.MeshStandardMaterial({
        name: mat.name,
        color: new THREE.Color(0xffebc6),
        emissive: new THREE.Color(0xffe2b0),
        emissiveIntensity: 4.5,
        roughness: 0.25,
        metalness: 0.0
      });
    }
    if (nm.indexOf("boardroom_pitch_screen") !== -1 && THREE.MeshStandardMaterial) {
      return new THREE.MeshStandardMaterial({
        name: mat.name,
        color: new THREE.Color(0x06080c),
        map: mat.map || null,
        emissive: new THREE.Color(0xffffff),
        emissiveMap: mat.map || null,
        emissiveIntensity: 1.25,
        roughness: 0.45,
        metalness: 0.0
      });
    }
    if (nm.indexOf("boardroom_skyline_arc") !== -1 && THREE.MeshStandardMaterial) {
      return new THREE.MeshStandardMaterial({
        name: mat.name,
        color: new THREE.Color(0x000000),
        map: mat.map || null,
        emissive: new THREE.Color(0xffffff),
        emissiveMap: mat.map || null,
        emissiveIntensity: 1.45,
        roughness: 1.0,
        metalness: 0.0,
        side: THREE.BackSide
      });
    }
    if (nm.indexOf("factory_roof_deck") !== -1 && typeof mat.clone === "function") {
      const cloned = mat.clone();
      cloned.color = new THREE.Color(0x28303a);
      cloned.roughness = 0.82;
      cloned.metalness = 0.24;
      return cloned;
    }
    if (nm.indexOf("factory_roof_truss") !== -1 && typeof mat.clone === "function") {
      const cloned = mat.clone();
      if (!cloned.vertexColors) {
        cloned.color = new THREE.Color(0x323b46);
      }
      cloned.roughness = 0.68;
      cloned.metalness = 0.38;
      return cloned;
    }
    // Hair cards: the path tracer has no alpha-to-coverage, so give it stochastic alpha instead of a hard 0.12 cutout
    // (keeps wisps, brows, stubble and the feathered hairline that COLOR_0 alpha carries).
    if (nm.indexOf("hair_card") !== -1 && typeof mat.clone === "function") {
      const cloned = mat.clone();
      cloned.transparent = true;
      cloned.alphaTest = 0;
      cloned.depthWrite = true;
      return cloned;
    }
    // Prevent three-gpu-pathtracer@0.0.28 grazing velvet sheen from whitening dark hoodies, navy blazers, and workwear
    if (typeof mat.sheen === "number" && mat.sheen > 0.05 && typeof mat.clone === "function") {
      const cloned = mat.clone();
      cloned.sheen = Math.min(mat.sheen, 0.05);
      cloned.sheenRoughness = Math.max(mat.sheenRoughness || 0.8, 0.85);
      return cloned;
    }
    return null;
  }

  function expandInstancedMeshForPathTracing(THREE, instMesh, material) {
    if (!THREE || !instMesh || !instMesh.geometry || !THREE.Mesh || !THREE.Matrix4) return null;
    const count = Math.max(0, instMesh.count || 0);
    if (count === 0) return null;
    const srcGeo = instMesh.geometry;
    if (!srcGeo.attributes || !srcGeo.attributes.position) return null;

    const instMat = new THREE.Matrix4();
    const worldMat = new THREE.Matrix4();
    const parentWorld = instMesh.matrixWorld || new THREE.Matrix4();
    const geos = [];

    for (let i = 0; i < count; i++) {
      instMesh.getMatrixAt(i, instMat);
      const det = instMat.determinant();
      if (!isFinite(det) || Math.abs(det) < 1e-12) continue;
      worldMat.multiplyMatrices(parentWorld, instMat);
      const g = srcGeo.clone();
      g.applyMatrix4(worldMat);
      geos.push(g);
    }

    if (geos.length === 0) return null;

    let mergedGeo = null;
    if (geos.length === 1) {
      mergedGeo = geos[0];
    } else if (typeof THREE.mergeGeometries === "function") {
      mergedGeo = THREE.mergeGeometries(geos, false);
      for (let i = 0; i < geos.length; i++) geos[i].dispose();
    } else {
      mergedGeo = geos[0];
      for (let i = 1; i < geos.length; i++) geos[i].dispose();
    }

    if (!mergedGeo) return null;
    const mesh = new THREE.Mesh(mergedGeo, material || instMesh.material);
    mesh.name = (instMesh.name || "instanced") + "_pt_baked";
    return mesh;
  }

  function buildRefractiveDynoBubbles(THREE, fluidBox) {
    if (!THREE || !fluidBox || !THREE.SphereGeometry || !THREE.mergeGeometries) return null;
    const center = new THREE.Vector3();
    const size = new THREE.Vector3();
    fluidBox.getCenter(center);
    fluidBox.getSize(size);
    const rad = Math.min(size.x, size.z) * 0.5;
    const h = size.y;
    const yMin = fluidBox.min.y;
    if (!(rad > 0.002 && h > 0.005)) return null;

    const bubbleGeos = [];
    const baseSphere = new THREE.SphereGeometry(1, 8, 6);
    const dummy = new THREE.Object3D();
    // Deterministic PRNG for organic micro-bubble scatter across inner borosilicate wall & volume (zero spiral alignment!)
    let seed = 0x51a7c3d9;
    const nextRand = function () {
      seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    let placed = 0;
    let attempts = 0;
    while (placed < 120 && attempts < 400) {
      attempts++;
      const wallCling = (placed < 72);
      const uY = nextRand();
      const tY = wallCling ? Math.pow(uY, 0.85) : uY;
      const y = yMin + h * (0.04 + 0.91 * tY);
      const ang = nextRand() * Math.PI * 2;
      const rFrac = wallCling
        ? (0.87 + 0.08 * nextRand())
        : (0.16 + 0.68 * Math.sqrt(nextRand()));
      const r = rad * rFrac;
      const lx = Math.cos(ang) * r;
      const lz = Math.sin(ang) * r;
      // Keep interior bubbles clear of the straight vertical 316 stainless return dip-tube at (-0.006, -0.005)
      if (!wallCling && Math.hypot(lx + 0.006, lz + 0.005) < 0.0062) continue;
      const sz = 0.00032 + Math.pow(nextRand(), 2.4) * 0.00078;
      dummy.position.set(center.x + lx, y, center.z + lz);
      dummy.scale.set(sz, sz * (wallCling ? 0.96 : 0.88), sz);
      dummy.updateMatrix();
      const g = baseSphere.clone();
      g.applyMatrix4(dummy.matrix);
      bubbleGeos.push(g);
      placed++;
    }
    baseSphere.dispose();
    const merged = THREE.mergeGeometries(bubbleGeos, false);
    for (let i = 0; i < bubbleGeos.length; i++) bubbleGeos[i].dispose();
    const mat = new THREE.MeshPhysicalMaterial({
      name: "PT_Dyno_AirBubbles",
      color: 0xffffff,
      transmission: 0.97,
      ior: 1.02,
      roughness: 0.015,
      metalness: 0.0,
      thickness: 0.0018,
      attenuationColor: new THREE.Color(0xd8f8de),
      attenuationDistance: 0.09
    });
    const mesh = new THREE.Mesh(merged, mat);
    mesh.name = "pt_dyno_air_bubbles";
    return mesh;
  }

  function disposePhysicalPathTracingMaterial(mat, seen) {
    if (!mat || seen.has(mat)) return;
    seen.add(mat);
    const u = mat.uniforms;
    if (u) {
      const disposeObj = function (val) {
        if (!val || seen.has(val)) return;
        seen.add(val);
        if (val.__ownerRenderTarget && typeof val.__ownerRenderTarget.dispose === "function" && !seen.has(val.__ownerRenderTarget)) {
          seen.add(val.__ownerRenderTarget);
          val.__ownerRenderTarget.dispose();
          if (val.__ownerRenderTarget.fsQuad && val.__ownerRenderTarget.fsQuad.material && typeof val.__ownerRenderTarget.fsQuad.material.dispose === "function") {
            val.__ownerRenderTarget.fsQuad.material.dispose();
          }
          return;
        }
        if (typeof val.dispose === "function") {
          val.dispose();
        }
        if (val.tex && typeof val.tex.dispose === "function") disposeObj(val.tex);
        if (val.index && typeof val.index.dispose === "function") disposeObj(val.index);
        if (val.position && typeof val.position.dispose === "function") disposeObj(val.position);
        if (val.bvhBounds && typeof val.bvhBounds.dispose === "function") disposeObj(val.bvhBounds);
        if (val.bvhContents && typeof val.bvhContents.dispose === "function") disposeObj(val.bvhContents);
        if (val.marginalWeights && typeof val.marginalWeights.dispose === "function") disposeObj(val.marginalWeights);
        if (val.conditionalWeights && typeof val.conditionalWeights.dispose === "function") disposeObj(val.conditionalWeights);
        if (val.map && typeof val.map.dispose === "function") disposeObj(val.map);
      };
      const keys = [
        "bvh",
        "attributesArray",
        "materialIndexAttribute",
        "materials",
        "textures",
        "lights",
        "iesProfiles",
        "envMapInfo",
        "stratifiedTexture",
        "stratifiedOffsetTexture"
      ];
      for (let i = 0; i < keys.length; i++) {
        const entry = u[keys[i]];
        if (entry && entry.value) disposeObj(entry.value);
      }
    }
    if (typeof mat.dispose === "function") mat.dispose();
  }

  function disposeWebGLPathTracerDeep(pt) {
    if (!pt) return;
    const seen = new Set();
    try {
      if (pt._pathTracer && pt._pathTracer.material) {
        disposePhysicalPathTracingMaterial(pt._pathTracer.material, seen);
      }
      if (pt._lowResPathTracer) {
        if (pt._lowResPathTracer.material) {
          disposePhysicalPathTracingMaterial(pt._lowResPathTracer.material, seen);
        }
        if (pt._lowResPathTracer._blendQuad && pt._lowResPathTracer._blendQuad.material && pt._lowResPathTracer._blendQuad.material.dispose) {
          pt._lowResPathTracer._blendQuad.material.dispose();
        }
        if (typeof pt._lowResPathTracer.dispose === "function") {
          pt._lowResPathTracer.dispose();
        }
      }
      if (pt._pathTracer && pt._pathTracer._blendQuad && pt._pathTracer._blendQuad.material && pt._pathTracer._blendQuad.material.dispose) {
        pt._pathTracer._blendQuad.material.dispose();
      }
      if (pt._colorBackground && typeof pt._colorBackground.dispose === "function") {
        pt._colorBackground.dispose();
        pt._colorBackground = null;
      }
      if (pt._internalBackground && typeof pt._internalBackground.dispose === "function") {
        pt._internalBackground.dispose();
        pt._internalBackground = null;
      }
      if (typeof pt.dispose === "function") {
        pt.dispose();
      }
    } catch (_err) {
      // Best-effort deep cleanup
    }
  }

  const PT_SCENE_DEFAULTS = Object.freeze({
    garage: Object.freeze({
      hdrUrl: IBL_PRESETS.garage.url,
      hdrExposure: 1.0,
      maxRadiance: 24.0,
      environmentIntensity: 0.26,
      backgroundColor: 0x05070c,
      exposure: 1.08,
      includeInstancedMeshes: false
    }),
    factory: Object.freeze({
      hdrUrl: IBL_PRESETS.factory.url,
      hdrExposure: 0.55,
      maxRadiance: 28.0,
      environmentIntensity: 0.45,
      backgroundColor: 0x06080c,
      exposure: 1.04,
      includeInstancedMeshes: true
    }),
    boardroom: Object.freeze({
      hdrUrl: IBL_PRESETS.boardroom.url,
      hdrExposure: 0.85,
      maxRadiance: 28.0,
      environmentIntensity: 0.52,
      backgroundColor: 0x162230,
      exposure: 1.02,
      includeInstancedMeshes: true
    }),
    depot_lot: Object.freeze({
      hdrUrl: IBL_PRESETS.depot_lot.url,
      hdrExposure: 0.82,
      maxRadiance: 46.0,
      environmentIntensity: 0.72,
      backgroundColor: 0x3b4a62,
      useHdrSkyBackground: true,
      exposure: 1.04,
      includeInstancedMeshes: true
    })
  });

  function createHybridPathTracer(opts) {
    const o = opts || {};
    const THREE = o.THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    const THREE_PT = o.THREE_PT || (typeof globalThis !== "undefined" ? globalThis.THREE_PT : null);
    const renderer = o.renderer || null;
    const scene = o.scene || null;
    const camera = o.camera || null;
    const presetName = (typeof o.preset === "string" && PT_SCENE_DEFAULTS[o.preset]) ? o.preset : "garage";
    const ptDefaults = PT_SCENE_DEFAULTS[presetName];
    const hdrUrl = typeof o.hdrUrl === "string" && o.hdrUrl.length > 0 ? o.hdrUrl : ptDefaults.hdrUrl;
    const hdrExposure = typeof o.hdrExposure === "number" && isFinite(o.hdrExposure) && o.hdrExposure > 0 ? o.hdrExposure : ptDefaults.hdrExposure;
    const hdrMaxRadiance = typeof o.maxRadiance === "number" && isFinite(o.maxRadiance) && o.maxRadiance > 0 ? o.maxRadiance : ptDefaults.maxRadiance;
    const envIntensity = typeof o.environmentIntensity === "number" && isFinite(o.environmentIntensity) ? o.environmentIntensity : ptDefaults.environmentIntensity;
    const bgHex = typeof o.backgroundColor === "number" ? o.backgroundColor : ptDefaults.backgroundColor;
    const includeInstancedMeshes = typeof o.includeInstancedMeshes === "boolean" ? o.includeInstancedMeshes : ptDefaults.includeInstancedMeshes;
    const customBuildLights = typeof o.buildLights === "function" ? o.buildLights : null;
    const onStatusChange = typeof o.onStatusChange === "function" ? o.onStatusChange : null;

    let enabled = false;
    let ready = false;
    let renderingSamples = false;
    let enablingPromise = null;
    let pathTracer = null;
    let denoiseMat = null;
    let denoiseQuad = null;
    let denoiseEnabled = o.enableDenoise !== false;
    let maxSamples = typeof o.maxSamples === "number" && o.maxSamples > 0 ? Math.round(o.maxSamples) : 384;
    let ptExposure = typeof o.exposure === "number" && o.exposure > 0 ? o.exposure : ptDefaults.exposure;
    let idleDelayMs = typeof o.idleDelayMs === "number" && o.idleDelayMs >= 0 ? o.idleDelayMs : 110;
    let bounces = typeof o.bounces === "number" ? o.bounces : 6;
    let transmissiveBounces = typeof o.transmissiveBounces === "number" ? o.transmissiveBounces : 10;
    let filterGlossyFactor = typeof o.filterGlossyFactor === "number" ? o.filterGlossyFactor : 0.45;

    let isMoving = false;
    let idleTimerMs = 0;
    let lastCamWorld = new Float32Array(16);
    let lastCamProj = new Float32Array(16);
    let hasCamSnapshot = false;
    let bvhBuildMs = 0;
    let ptTextureLayers = 0;
    let ptSampleClamp = false;
    let normalizedVertexColorMeshes = 0;
    let expandedInstancedMeshes = 0;
    let hdrEvRange = 0;
    let lastNotifiedSample = -1;

    function notifyStatus() {
      if (onStatusChange) {
        try { onStatusChange(getStatus()); } catch (_e) {}
      }
    }

    function snapshotCameraMatrices() {
      if (!camera) return false;
      camera.updateMatrixWorld();
      const wm = camera.matrixWorld && camera.matrixWorld.elements;
      const pm = camera.projectionMatrix && camera.projectionMatrix.elements;
      if (!wm || !pm) return false;
      let changed = !hasCamSnapshot;
      if (!changed) {
        for (let i = 0; i < 16; i++) {
          if (Math.abs(wm[i] - lastCamWorld[i]) > 1e-5 || Math.abs(pm[i] - lastCamProj[i]) > 1e-5) {
            changed = true;
            break;
          }
        }
      }
      if (changed) {
        for (let i = 0; i < 16; i++) {
          lastCamWorld[i] = wm[i];
          lastCamProj[i] = pm[i];
        }
        hasCamSnapshot = true;
      }
      return changed;
    }

    let denoiseOverride = null;
    function syncDenoiseUniforms(samples) {
      if (!denoiseMat || !denoiseMat.uniforms) return;
      const s = Math.max(1, samples || 1);
      if (s < 16) {
        denoiseMat.uniforms.sigma.value = 3.2;
        denoiseMat.uniforms.kSigma.value = 1.5;
        denoiseMat.uniforms.threshold.value = 0.16;
      } else if (s < 48) {
        denoiseMat.uniforms.sigma.value = 2.6;
        denoiseMat.uniforms.kSigma.value = 1.5;
        denoiseMat.uniforms.threshold.value = 0.13;
      } else if (s < 256) {
        denoiseMat.uniforms.sigma.value = 2.1;
        denoiseMat.uniforms.kSigma.value = 1.5;
        denoiseMat.uniforms.threshold.value = 0.105;
      } else {
        // Chrome and other glossy reflections only settle past about 256 samples (blind round 3, T18: at 96 the
        // denoiser turned their leftover noise into blocky, stair-stepped wrench rims), so the frame keeps refining
        // to 384 and the denoiser steps back to keep the detail.
        denoiseMat.uniforms.sigma.value = 1.6;
        denoiseMat.uniforms.kSigma.value = 1.5;
        denoiseMat.uniforms.threshold.value = 0.09;
      }
      if (denoiseOverride) {
        for (const k in denoiseOverride) if (denoiseMat.uniforms[k]) denoiseMat.uniforms[k].value = denoiseOverride[k];
      }
    }

    function presentTarget(target) {
      if (!renderer || !target) return;
      const prevTone = renderer.toneMapping;
      const prevExp = renderer.toneMappingExposure;
      const prevCS = getRendererColorSpace(renderer);
      const prevAutoClear = renderer.autoClear;
      const prevRT = renderer.getRenderTarget ? renderer.getRenderTarget() : null;

      renderer.setRenderTarget(null);
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = ptExposure;
      setRendererColorSpace(renderer, THREE.SRGBColorSpace);
      renderer.autoClear = false;

      if (denoiseEnabled && denoiseQuad && denoiseMat) {
        syncDenoiseUniforms(pathTracer ? pathTracer.samples : 1);
        denoiseMat.uniforms.map.value = target.texture;
        denoiseMat.uniforms.opacity.value = 1.0;
        denoiseQuad.render(renderer);
      } else if (pathTracer && pathTracer._quad) {
        pathTracer._quad.material.map = target.texture;
        pathTracer._quad.material.opacity = 1.0;
        pathTracer._quad.render(renderer);
      }

      if (renderer.setRenderTarget) renderer.setRenderTarget(prevRT);
      renderer.toneMapping = prevTone;
      renderer.toneMappingExposure = prevExp;
      setRendererColorSpace(renderer, prevCS);
      renderer.autoClear = prevAutoClear;
    }

    function buildPhysicalGarageLights() {
      const lights = [];
      if (!THREE_PT || typeof THREE_PT.ShapedAreaLight !== "function") return lights;

      const deskLampArea = new THREE_PT.ShapedAreaLight(0xffc27a, 34.0, 0.22, 0.22);
      deskLampArea.isCircular = true;
      deskLampArea.position.set(-0.58, 1.54, -2.26);
      deskLampArea.lookAt(-0.82, 0.94, -2.36);
      lights.push(deskLampArea);

      const dynoBackBounce = new THREE_PT.ShapedAreaLight(0xffdba6, 15.0, 0.28, 0.22);
      dynoBackBounce.position.set(-0.78, 1.24, -2.72);
      dynoBackBounce.lookAt(-0.80, 1.04, -2.34);
      lights.push(dynoBackBounce);

      const benchShopArea = new THREE_PT.ShapedAreaLight(0xffe8c6, 15.5, 1.50, 0.28);
      benchShopArea.position.set(-0.45, 2.52, -1.35);
      benchShopArea.lookAt(-0.65, 0.90, -2.25);
      lights.push(benchShopArea);

      const carBayStrip = new THREE_PT.ShapedAreaLight(0xfff1d8, 62.0, 1.55, 0.36);
      carBayStrip.position.set(-0.82, 2.48, -1.78);
      carBayStrip.lookAt(-2.05, 0.88, -0.78);
      lights.push(carBayStrip);

      const centerBayStrip = new THREE_PT.ShapedAreaLight(0xffebd0, 42.0, 1.40, 0.34);
      centerBayStrip.position.set(-0.14, 2.46, -0.58);
      centerBayStrip.lookAt(-2.12, 0.92, -1.28);
      lights.push(centerBayStrip);

      const windowPortal = new THREE_PT.ShapedAreaLight(0x8eaed8, 3.0, 1.25, 0.95);
      windowPortal.position.set(-3.28, 1.72, -0.35);
      windowPortal.lookAt(0.0, 1.15, -1.15);
      lights.push(windowPortal);

      return lights;
    }

    function buildPhysicalFactoryLights() {
      const lights = [];
      if (!THREE_PT || typeof THREE_PT.ShapedAreaLight !== "function") return lights;

      let bayW = 18.0;
      let bayH = 12.0;
      let ceilY = 5.45;
      if (scene && scene.userData && scene.userData.__factoryPtBounds) {
        const b = scene.userData.__factoryPtBounds;
        if (typeof b.width === "number" && b.width > 4) bayW = b.width;
        if (typeof b.height === "number" && b.height > 4) bayH = b.height;
        if (typeof b.wallH === "number" && b.wallH > 3) ceilY = b.wallH - 0.84;
      }

      // Physical overhead high-bay LED ShapedAreaLight panels evenly illuminating CNC, Wash Tunnel & Shipping Bays
      const cols = bayW >= 26 ? 4 : 3;
      const rows = bayH >= 18 ? 3 : 2;
      const panelW = Math.min(3.8, (bayW / cols) * 0.62);
      const panelD = Math.min(3.2, (bayH / rows) * 0.56);
      const panelIntensity = bayW >= 26 ? 13.5 : 12.5;
      for (let c = 0; c < cols; c++) {
        const px = ((c + 0.5) / cols) * bayW;
        for (let r = 0; r < rows; r++) {
          const pz = ((r + 0.5) / rows) * bayH;
          const bayLight = new THREE_PT.ShapedAreaLight(0xfff1dc, panelIntensity, panelW, panelD);
          bayLight.position.set(px, ceilY, pz);
          bayLight.lookAt(px, 0.0, pz);
          lights.push(bayLight);
        }
      }

      // Subtle bounced industrial ambient uplight fill illuminating steel Warren roof trusses & corrugated ceiling deck
      const upCols = Math.max(2, cols - 1);
      const upRows = Math.max(2, rows);
      const upW = Math.min(4.8, (bayW / upCols) * 0.72);
      const upD = Math.min(4.2, (bayH / upRows) * 0.68);
      for (let uc = 0; uc < upCols; uc++) {
        const ux = ((uc + 0.5) / upCols) * bayW;
        for (let ur = 0; ur < upRows; ur++) {
          const uz = ((ur + 0.5) / upRows) * bayH;
          const ceilingBounce = new THREE_PT.ShapedAreaLight(0xd8e2ec, 4.8, upW, upD);
          ceilingBounce.position.set(ux, Math.max(3.1, ceilY - 1.55), uz);
          ceilingBounce.lookAt(ux, ceilY + 2.4, uz);
          lights.push(ceilingBounce);
        }
      }

      // Cool overcast Michigan daylight shipping dock bay portals along the East wall (+X facing -X into dock corridor)
      const dockZs = (scene && scene.userData && Array.isArray(scene.userData.__factoryDockZs) && scene.userData.__factoryDockZs.length > 0)
        ? scene.userData.__factoryDockZs
        : [bayH * 0.32, bayH * 0.68];
      for (let d = 0; d < dockZs.length; d++) {
        const dz = dockZs[d];
        const dockPortal = new THREE_PT.ShapedAreaLight(0xcfe2f8, 18.0, 2.8, 2.2);
        dockPortal.position.set(bayW + 1.48, 2.55, dz);
        dockPortal.lookAt(bayW - 3.0, 1.0, dz);
        lights.push(dockPortal);
      }

      return lights;
    }

    function buildPhysicalBoardroomLights() {
      const lights = [];
      if (!THREE_PT || typeof THREE_PT.ShapedAreaLight !== "function") return lights;

      // Primary cool overcast Detroit 18th-floor curtain-wall window daylight panels (raking cleanly from -Z)
      const winLeft = new THREE_PT.ShapedAreaLight(0xd6e6ff, 11.5, 3.6, 2.6);
      winLeft.position.set(-1.95, 1.88, -3.42);
      winLeft.lookAt(-0.4, 0.95, 0.25);
      lights.push(winLeft);

      const winRight = new THREE_PT.ShapedAreaLight(0xd6e6ff, 13.5, 3.6, 2.6);
      winRight.position.set(1.95, 1.88, -3.42);
      winRight.lookAt(0.2, 0.95, 0.25);
      lights.push(winRight);

      // Warm linear brass ceiling pendants directly above the book-matched walnut conference table
      const pendBack = new THREE_PT.ShapedAreaLight(0xffe0b2, 13.0, 2.65, 0.22);
      pendBack.position.set(0.0, 2.64, -0.45);
      pendBack.lookAt(0.0, 0.75, -0.45);
      lights.push(pendBack);

      const pendFront = new THREE_PT.ShapedAreaLight(0xffe0b2, 14.5, 2.65, 0.22);
      pendFront.position.set(0.0, 2.64, 0.18);
      pendFront.lookAt(0.0, 0.75, 0.18);
      lights.push(pendFront);

      // Soft warm interior front-fill so seated executives' faces & walnut prototype have sculpted 3/4 depth
      const frontFill = new THREE_PT.ShapedAreaLight(0xffead0, 5.5, 2.4, 1.6);
      frontFill.position.set(1.85, 2.15, 2.65);
      frontFill.lookAt(-0.15, 1.05, -0.45);
      lights.push(frontFill);

      return lights;
    }

    function buildPhysicalDepotLotLights() {
      const lights = [];
      if (!THREE_PT || typeof THREE_PT.ShapedAreaLight !== "function") return lights;

      // Overhead orange-canopy recessed vapor-tight LED panels seated cleanly below fixture lenses (y=3.92)
      const canopyXs = [-7.2, -2.4, 2.4, 7.2];
      for (let i = 0; i < canopyXs.length; i++) {
        const lx = canopyXs[i];
        const canopyLed = new THREE_PT.ShapedAreaLight(0xffd699, 26.0, 1.35, 0.42);
        canopyLed.position.set(lx, 3.92, -7.15);
        canopyLed.lookAt(lx, 0.0, -7.15);
        lights.push(canopyLed);
      }

      // Soft low-angle 6:30 AM golden sunrise key raking warmly across sculpted pickups, crew & corrugated facade
      const sunKey = new THREE_PT.ShapedAreaLight(0xffd2a8, 33.0, 9.5, 5.0);
      sunKey.position.set(22.0, 5.8, 10.5);
      sunKey.lookAt(0.0, 1.35, -2.6);
      lights.push(sunKey);

      // Warm sodium-vapor parking lot pole downlights flanking the loading apron
      const poleCoords = [[-10.8, 5.2], [10.8, 5.2]];
      for (let p = 0; p < poleCoords.length; p++) {
        const px = poleCoords[p][0];
        const pz = poleCoords[p][1];
        const poleLight = new THREE_PT.ShapedAreaLight(0xffbe68, 22.0, 1.45, 0.50);
        poleLight.position.set(px, 7.55, pz);
        poleLight.lookAt(px * 0.72, 0.0, pz * 0.55);
        lights.push(poleLight);
      }

      return lights;
    }

    function buildPhysicalSceneLights() {
      if (customBuildLights) {
        const custom = customBuildLights(THREE, THREE_PT, scene);
        if (Array.isArray(custom)) return custom;
      }
      if (presetName === "factory") return buildPhysicalFactoryLights();
      if (presetName === "boardroom") return buildPhysicalBoardroomLights();
      if (presetName === "depot_lot") return buildPhysicalDepotLotLights();
      return buildPhysicalGarageLights();
    }

    async function buildPathTracerFromScene() {
      if (!THREE || !THREE_PT || !THREE_PT.WebGLPathTracer || !renderer || !scene || !camera) {
        throw new Error("HybridPathTracer requires THREE, THREE_PT.WebGLPathTracer, renderer, scene, and camera");
      }

      // 1. Load true Radiance .hdr IBL for physical multi-bounce path tracing
      let hdrResult = null;
      try {
        hdrResult = await loadHdrEquirectTexture({
          THREE: THREE,
          renderer: renderer,
          preset: presetName,
          url: hdrUrl,
          hdrExposure: hdrExposure,
          maxRadiance: hdrMaxRadiance,
          fetch: o.fetch
        });
      } catch (_hdrErr) {
        hdrResult = null;
      }

      if (!enabled) {
        if (hdrResult && hdrResult.texture) hdrResult.texture.dispose();
        return;
      }

      // 2. Construct WebGLPathTracer cleanly, filtering known upstream three-gpu-pathtracer@0.0.28 deprecation noise
      const isUpstreamPtWarn = function (msg) {
        if (typeof msg !== "string") return false;
        return (
          msg.indexOf("WebGLPathTracer") !== -1 ||
          msg.indexOf("THREE.Clock") !== -1 ||
          msg.indexOf("maxLeafTris") !== -1 ||
          msg.indexOf("iridescenceThicknessRange") !== -1 ||
          msg.indexOf("KHR_parallel_shader_compile") !== -1
        );
      };
      const withUpstreamPtWarnFilter = function (fn) {
        const origWarn = typeof console !== "undefined" ? console.warn : null;
        if (origWarn) {
          console.warn = function (msg) {
            if (isUpstreamPtWarn(msg)) return;
            return origWarn.apply(console, arguments);
          };
        }
        try {
          return fn();
        } finally {
          if (origWarn) console.warn = origWarn;
        }
      };
      const withUpstreamPtWarnFilterAsync = async function (fn) {
        const origWarn = typeof console !== "undefined" ? console.warn : null;
        if (origWarn) {
          console.warn = function (msg) {
            if (isUpstreamPtWarn(msg)) return;
            return origWarn.apply(console, arguments);
          };
        }
        try {
          return await fn();
        } finally {
          if (origWarn) console.warn = origWarn;
        }
      };

      const pt = withUpstreamPtWarnFilter(function () {
        return new THREE_PT.WebGLPathTracer(renderer);
      });

      pt.bounces = bounces;
      pt.transmissiveBounces = transmissiveBounces;
      pt.filterGlossyFactor = filterGlossyFactor;
      pt.multipleImportanceSampling = true;
      pt.renderScale = 1.0;
      pt.minSamples = 1;
      pt.renderDelay = 0;
      pt.fadeDuration = 0;
      pt.tiles.set(2, 2);
      pt.textureSize.set(1024, 1024);
      pt.rasterizeScene = false;
      pt.enablePathTracing = true;
      pt.renderToCanvas = true;
      ptSampleClamp = applyPathTracerSampleClamp(pt);
      if (!ptSampleClamp && typeof console !== "undefined") console.warn("[path tracer] sample clamp not applied: the vendor shader changed");

      denoiseMat = createDenoisePresentationMaterial(THREE, THREE_PT);
      if (denoiseMat && (THREE_PT.FullScreenQuad || THREE.FullScreenQuad)) {
        const FSQ = THREE_PT.FullScreenQuad || THREE.FullScreenQuad;
        denoiseQuad = new FSQ(denoiseMat);
      }

      pt.renderToCanvasCallback = function (target) {
        presentTarget(target);
      };

      // 3. Temporarily snapshot & upgrade scene for setScene() BVH + GPU texture bake, then restore raster scene verbatim!
      const savedVisibility = [];
      const savedMaterials = [];
      const tempMaterials = [];
      const tempMeshes = [];
      const tempLights = [];
      let tempBubbles = null;
      const matCache = new Map();
      let fluidBox = null;
      normalizedVertexColorMeshes = 0;
      expandedInstancedMeshes = 0;

      const prevEnv = scene.environment;
      const prevEnvIntensity = scene.environmentIntensity;
      const prevBg = scene.background;

      try {
        scene.updateMatrixWorld(true);
        const instancedToExpand = [];
        const upgradeOne = function (m) {
          if (!m) return m;
          if (matCache.has(m)) return matCache.get(m);
          const upgraded = configureMaterialForPathTracing(THREE, m);
          if (upgraded) {
            tempMaterials.push(upgraded);
            matCache.set(m, upgraded);
            return upgraded;
          }
          matCache.set(m, m);
          return m;
        };

        if (scene && scene.userData && scene.userData.__epiphanyPbrRig && typeof scene.userData.__epiphanyPbrRig.enrichRoot === "function") {
          scene.userData.__epiphanyPbrRig.enrichRoot(scene);
        }

        scene.traverseVisible(function (obj) {
          if (obj.userData && obj.userData.ptIgnore) {
            savedVisibility.push([obj, obj.visible]);
            obj.visible = false;
            return;
          }
          if (obj.isLight) {
            savedVisibility.push([obj, obj.visible]);
            obj.visible = false;
            return;
          }
          if (obj.isPoints || obj.isSprite || obj.isLine) {
            savedVisibility.push([obj, obj.visible]);
            obj.visible = false;
            return;
          }
          if (!obj.isMesh) return;

          const objName = (obj.name || "").toLowerCase();
          const parentName = (obj.parent && obj.parent.name ? obj.parent.name : "").toLowerCase();
          const matArr = Array.isArray(obj.material) ? obj.material : [obj.material];
          const matNames = matArr.map(function (m) { return m && m.name ? m.name.toLowerCase() : ""; });

          const hasCustomShaderOrAdditive = matArr.some(function (m) {
            if (!m) return false;
            return !!(
              m.isShaderMaterial ||
              (THREE.AdditiveBlending !== undefined && m.blending === THREE.AdditiveBlending)
            );
          });
          const isPreservedDielectric = matNames.some(function (mn) {
            return (
              mn.indexOf("borosilicate") !== -1 ||
              mn.indexOf("glass") !== -1 ||
              mn.indexOf("pvc_curtain") !== -1 ||
              mn.indexOf("acrylic_tube") !== -1 ||
              mn.indexOf("dyno_fluid") !== -1 ||
              mn.indexOf("dyno_meniscus") !== -1
            );
          });

          const isRasterHelper = (
            hasCustomShaderOrAdditive ||
            matArr.every(function (m) { return !m || m.visible === false; }) ||
            objName.indexOf("contact_ao") !== -1 ||
            parentName.indexOf("contact_ao") !== -1 ||
            matNames.some(function (mn) { return mn.indexOf("contact_ao") !== -1; }) ||
            objName === "floor_oil_stains" ||
            (obj.isInstancedMesh && !includeInstancedMeshes) ||
            (matArr.length === 1 && matArr[0] && matArr[0].transparent && matArr[0].depthWrite === false && !isPreservedDielectric)
          );

          if (isRasterHelper) {
            savedVisibility.push([obj, obj.visible]);
            obj.visible = false;
            return;
          }

          if (!obj.visible) return;

          if (obj.isInstancedMesh) {
            savedVisibility.push([obj, obj.visible]);
            obj.visible = false;
            if ((obj.count || 0) > 0 && obj.geometry) {
              if (normalizeGeometryVertexColors(obj.geometry, THREE)) {
                normalizedVertexColorMeshes++;
              }
              instancedToExpand.push(obj);
            }
            return;
          }

          if (presetName === "garage" && (objName.indexOf("dyno_fluid") !== -1 || matNames.some(function (mn) { return mn.indexOf("dyno_fluid") !== -1; }))) {
            const b = new THREE.Box3().setFromObject(obj);
            fluidBox = fluidBox ? fluidBox.union(b) : b;
          }

          if (obj.geometry && normalizeGeometryVertexColors(obj.geometry, THREE)) {
            normalizedVertexColorMeshes++;
          }

          if (Array.isArray(obj.material)) {
            let changed = false;
            const nextArr = obj.material.map(function (m) {
              const u = upgradeOne(m);
              if (u !== m) changed = true;
              return u;
            });
            if (changed) {
              savedMaterials.push([obj, obj.material]);
              obj.material = nextArr;
            }
          } else if (obj.material) {
            const u = upgradeOne(obj.material);
            if (u !== obj.material) {
              savedMaterials.push([obj, obj.material]);
              obj.material = u;
            }
          }
        });

        // Expand visible non-helper InstancedMeshes into world-space static meshes for BVH bake
        for (let i = 0; i < instancedToExpand.length; i++) {
          const im = instancedToExpand[i];
          const mat = Array.isArray(im.material) ? im.material.map(upgradeOne) : upgradeOne(im.material);
          const baked = expandInstancedMeshForPathTracing(THREE, im, mat);
          if (baked) {
            scene.add(baked);
            tempMeshes.push(baked);
            expandedInstancedMeshes++;
          }
        }

        if (fluidBox) {
          tempBubbles = buildRefractiveDynoBubbles(THREE, fluidBox);
          if (tempBubbles) scene.add(tempBubbles);
        }

        const ptLights = buildPhysicalSceneLights();
        for (let i = 0; i < ptLights.length; i++) {
          scene.add(ptLights[i]);
          tempLights.push(ptLights[i]);
        }

        if (hdrResult && hdrResult.texture) {
          scene.environment = hdrResult.texture;
          scene.environmentIntensity = envIntensity;
          hdrEvRange = hdrResult.evRange;
        }
        const useHdrSky = !!(ptDefaults.useHdrSkyBackground && hdrResult && hdrResult.texture);
        scene.background = useHdrSky ? null : new THREE.Color(bgHex);

        ptTextureLayers = countPathTracerTextureLayers(scene);
        const layerSize = ptTextureLayerSize(ptTextureLayers);
        pt.textureSize.set(layerSize, layerSize);
        const t0 = typeof performance !== "undefined" ? performance.now() : Date.now();
        await withUpstreamPtWarnFilterAsync(function () {
          return pt.setScene(scene, camera);
        });
        if (useHdrSky) {
          if (pt._pathTracer && pt._pathTracer.material) {
            pt._pathTracer.material.backgroundAlpha = 1.0;
          }
          if (pt._lowResPathTracer && pt._lowResPathTracer.material) {
            pt._lowResPathTracer.material.backgroundAlpha = 1.0;
          }
        }
        const t1 = typeof performance !== "undefined" ? performance.now() : Date.now();
        bvhBuildMs = Math.round(t1 - t0);
      } finally {
        // Restore raster scene immediately so 60 FPS rasterization while moving is 100% unchanged!
        scene.environment = prevEnv;
        scene.environmentIntensity = prevEnvIntensity;
        scene.background = prevBg;
        for (let i = 0; i < tempLights.length; i++) {
          scene.remove(tempLights[i]);
          if (typeof tempLights[i].dispose === "function") tempLights[i].dispose();
        }
        for (let i = 0; i < tempMeshes.length; i++) {
          scene.remove(tempMeshes[i]);
          if (tempMeshes[i].geometry && typeof tempMeshes[i].geometry.dispose === "function") {
            tempMeshes[i].geometry.dispose();
          }
        }
        if (tempBubbles) {
          scene.remove(tempBubbles);
          if (tempBubbles.geometry) tempBubbles.geometry.dispose();
          if (tempBubbles.material) tempBubbles.material.dispose();
          tempBubbles = null;
        }
        for (let i = 0; i < savedMaterials.length; i++) {
          savedMaterials[i][0].material = savedMaterials[i][1];
        }
        for (let i = 0; i < tempMaterials.length; i++) {
          if (typeof tempMaterials[i].dispose === "function") tempMaterials[i].dispose();
        }
        for (let i = 0; i < savedVisibility.length; i++) {
          savedVisibility[i][0].visible = savedVisibility[i][1];
        }
        if (hdrResult && hdrResult.texture) {
          hdrResult.texture.dispose();
        }
      }

      if (!enabled) {
        disposeWebGLPathTracerDeep(pt);
        if (denoiseQuad) { denoiseQuad.dispose(); denoiseQuad = null; }
        if (denoiseMat) { denoiseMat.dispose(); denoiseMat = null; }
        return;
      }

      pathTracer = pt;
      ready = true;
      isMoving = false;
      idleTimerMs = idleDelayMs;
      hasCamSnapshot = false;
      snapshotCameraMatrices();
      pathTracer.updateCamera();
      pathTracer.reset();
      lastNotifiedSample = 0;
      notifyStatus();
    }

    async function enable() {
      if (enabled && ready) return getStatus();
      enabled = true;
      notifyStatus();
      if (!enablingPromise) {
        enablingPromise = buildPathTracerFromScene().finally(function () {
          enablingPromise = null;
        });
      }
      await enablingPromise;
      return getStatus();
    }

    function disable() {
      enabled = false;
      ready = false;
      isMoving = false;
      idleTimerMs = 0;
      hasCamSnapshot = false;
      lastNotifiedSample = -1;
      if (denoiseQuad) {
        denoiseQuad.dispose();
        denoiseQuad = null;
      }
      if (denoiseMat) {
        denoiseMat.dispose();
        denoiseMat = null;
      }
      if (pathTracer) {
        disposeWebGLPathTracerDeep(pathTracer);
        pathTracer = null;
      }
      notifyStatus();
      return getStatus();
    }

    async function toggle() {
      if (enabled) return disable();
      return await enable();
    }

    function renderFrame(dt, elapsed, rasterRenderFn) {
      if (renderingSamples) return;
      if (!enabled || !ready || !pathTracer) {
        if (typeof rasterRenderFn === "function") rasterRenderFn();
        return;
      }

      const camMoved = snapshotCameraMatrices();
      const dtMs = Math.max(0, (dt || 0.016) * 1000);
      if (camMoved) {
        isMoving = true;
        idleTimerMs = 0;
        if (pathTracer.samples > 0) {
          pathTracer.reset();
          lastNotifiedSample = 0;
        }
        if (typeof rasterRenderFn === "function") rasterRenderFn();
        return;
      }

      if (isMoving) {
        idleTimerMs += dtMs;
        if (idleTimerMs < idleDelayMs) {
          if (typeof rasterRenderFn === "function") rasterRenderFn();
          return;
        }
        isMoving = false;
        pathTracer.updateCamera();
        pathTracer.reset();
        lastNotifiedSample = 0;
        notifyStatus();
      }

      if (pathTracer.samples < maxSamples) {
        const prevTone = renderer.toneMapping;
        const prevExp = renderer.toneMappingExposure;
        const prevCS = getRendererColorSpace(renderer);
        renderer.toneMapping = THREE.ACESFilmicToneMapping;
        renderer.toneMappingExposure = ptExposure;
        setRendererColorSpace(renderer, THREE.SRGBColorSpace);
        const origWarn = typeof console !== "undefined" ? console.warn : null;
        if (origWarn) {
          console.warn = function (msg) {
            if (typeof msg === "string" && msg.indexOf("KHR_parallel_shader_compile") !== -1) return;
            return origWarn.apply(console, arguments);
          };
        }
        try {
          pathTracer.renderSample();
        } finally {
          if (origWarn) console.warn = origWarn;
          renderer.toneMapping = prevTone;
          renderer.toneMappingExposure = prevExp;
          setRendererColorSpace(renderer, prevCS);
        }

        const rounded = Math.floor(pathTracer.samples);
        if (rounded !== lastNotifiedSample) {
          lastNotifiedSample = rounded;
          notifyStatus();
        }
      } else {
        presentTarget(pathTracer.target);
      }
    }

    async function renderSamples(targetSpp, runOpts) {
      const target = Math.max(1, Math.round(targetSpp || 64));
      if (!enabled || !ready) {
        await enable();
      }
      if (!pathTracer) return getStatus();

      const ro = runOpts || {};
      if (typeof ro.denoise === "boolean") denoiseEnabled = ro.denoise;
      if (typeof ro.exposure === "number" && ro.exposure > 0) ptExposure = ro.exposure;
      if (target > maxSamples) maxSamples = target;

      renderingSamples = true;
      snapshotCameraMatrices();
      isMoving = false;
      idleTimerMs = idleDelayMs;
      pathTracer.updateCamera();
      pathTracer.reset();

      const gl = renderer && renderer.getContext ? renderer.getContext() : null;
      const t0 = typeof performance !== "undefined" ? performance.now() : Date.now();
      let lastYield = t0;

      const prevTone = renderer.toneMapping;
      const prevExp = renderer.toneMappingExposure;
      const prevCS = getRendererColorSpace(renderer);
      const origWarn = typeof console !== "undefined" ? console.warn : null;
      if (origWarn) {
        console.warn = function (msg) {
          if (typeof msg === "string" && msg.indexOf("KHR_parallel_shader_compile") !== -1) return;
          return origWarn.apply(console, arguments);
        };
      }

      try {
        while (enabled && pathTracer && pathTracer.samples < target) {
          renderer.toneMapping = THREE.ACESFilmicToneMapping;
          renderer.toneMappingExposure = ptExposure;
          setRendererColorSpace(renderer, THREE.SRGBColorSpace);
          pathTracer.renderSample();
          if (pathTracer.isCompiling) {
            await new Promise(function (r) { setTimeout(r, 10); });
            continue;
          }
          const now = typeof performance !== "undefined" ? performance.now() : Date.now();
          if (now - lastYield > 80) {
            await new Promise(function (r) { setTimeout(r, 0); });
            lastYield = now;
          }
        }
        if (enabled && pathTracer && pathTracer.target) {
          presentTarget(pathTracer.target);
        }
        if (gl && typeof gl.finish === "function") {
          gl.finish();
        }
      } finally {
        renderingSamples = false;
        snapshotCameraMatrices();
        if (origWarn) console.warn = origWarn;
        renderer.toneMapping = prevTone;
        renderer.toneMappingExposure = prevExp;
        setRendererColorSpace(renderer, prevCS);
      }

      const elapsedMs = Math.round((typeof performance !== "undefined" ? performance.now() : Date.now()) - t0);
      lastNotifiedSample = Math.floor(pathTracer ? pathTracer.samples : 0);
      notifyStatus();
      const st = getStatus();
      st.renderMs = elapsedMs;
      return st;
    }

    function getStatus() {
      return {
        preset: presetName,
        enabled: enabled,
        ready: ready,
        compiling: !!(pathTracer && pathTracer.isCompiling),
        samples: pathTracer ? Number(pathTracer.samples.toFixed(2)) : 0,
        maxSamples: maxSamples,
        denoiseEnabled: denoiseEnabled,
        isMoving: isMoving,
        bvhBuildMs: bvhBuildMs,
        textureLayers: ptTextureLayers,
        textureLayerSize: pathTracer && pathTracer.textureSize ? pathTracer.textureSize.x : 0,
        sampleClamp: ptSampleClamp ? PT_SAMPLE_CLAMP : 0,
        normalizedVertexColorMeshes: normalizedVertexColorMeshes,
        expandedInstancedMeshes: expandedInstancedMeshes,
        hdrEvRange: hdrEvRange,
        bounces: bounces,
        transmissiveBounces: transmissiveBounces,
        filterGlossyFactor: filterGlossyFactor,
        exposure: ptExposure
      };
    }

    return {
      enable: enable,
      disable: disable,
      toggle: toggle,
      isEnabled: function () { return enabled; },
      isReady: function () { return ready; },
      setDenoise: function (on) { denoiseEnabled = !!on; notifyStatus(); },
      // Proof hook: fixed denoiser uniforms ({ sigma, kSigma, threshold }) instead of the per-sample-count schedule; null restores it
      setDenoiseOverride: function (params) { denoiseOverride = params || null; },
      // Proof hook: turn the per-sample clamp off (false) or back on, for before/after captures
      setSampleClamp: function (on) {
        const mat = pathTracer && pathTracer._pathTracer && pathTracer._pathTracer.material;
        if (!mat || !ptSampleClamp) return;
        const defines = Object.assign({}, mat.defines);
        if (on) defines.EPI_SAMPLE_CLAMP = PT_SAMPLE_CLAMP.toFixed(1); else delete defines.EPI_SAMPLE_CLAMP;
        mat.defines = defines;
        mat.needsUpdate = true;
        if (pathTracer.reset) pathTracer.reset();
      },
      setMaxSamples: function (n) { if (typeof n === "number" && n >= 1) maxSamples = Math.round(n); },
      setExposure: function (v) { if (typeof v === "number" && v > 0) ptExposure = v; },
      reset: function () { if (pathTracer) pathTracer.reset(); },
      renderFrame: renderFrame,
      renderSamples: renderSamples,
      getStatus: getStatus,
      dispose: disable
    };
  }

  return {
    PRESETS: PRESETS,
    IBL_PRESETS: IBL_PRESETS,
    linearizeDepth: linearizeDepth,
    computeCircleOfConfusion: computeCircleOfConfusion,
    parseRadianceHdr: parseRadianceHdr,
    expandSrgbPixelToHdrLinear: expandSrgbPixelToHdrLinear,
    getPreset: getPreset,
    getIblPreset: getIblPreset,
    loadPhotographicIBL: loadPhotographicIBL,
    loadHdrEquirectTexture: loadHdrEquirectTexture,
    normalizeGeometryVertexColors: normalizeGeometryVertexColors,
    expandInstancedMeshForPathTracing: expandInstancedMeshForPathTracing,
    configureMaterialForPathTracing: configureMaterialForPathTracing,
    ptTextureLayerSize: ptTextureLayerSize,
    PT_TEXTURE_ARRAY_BUDGET_BYTES: PT_TEXTURE_ARRAY_BUDGET_BYTES,
    patchPathTracerSampleClamp: patchPathTracerSampleClamp,
    PT_SAMPLE_CLAMP: PT_SAMPLE_CLAMP,
    applyCleanShadowBias: applyCleanShadowBias,
    installPcssContactShadows: installPcssContactShadows,
    createSsrShader: createSsrShader,
    applyMaxAnisotropy: applyMaxAnisotropy,
    upgradeStandardToPhysical: upgradeStandardToPhysical,
    createCameraOpticsPipeline: createCameraOpticsPipeline,
    createHybridPathTracer: createHybridPathTracer,
    getPbrShaders: resolvePbrShaders
  };
});
