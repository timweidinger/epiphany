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

  const PRESETS = Object.freeze({
    garage: Object.freeze({
      name: "garage",
      ssao: Object.freeze({
        enabled: true,
        strength: 0.62,
        radius: 0.24,
        bias: 0.012,
        maxDist: 10.5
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
        strength: 0.14,
        radius: 0.36,
        threshold: 1.42
      }),
      grade: Object.freeze({
        exposure: 1.06,
        contrast: 0.20,
        saturation: 1.10,
        vignette: 0.18,
        chroma: 0.00055,
        grain: 0.016,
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
        strength: 0.16,
        radius: 0.35,
        threshold: 1.38
      }),
      grade: Object.freeze({
        exposure: 1.08,
        contrast: 0.19,
        saturation: 1.07,
        vignette: 0.18,
        chroma: 0.00055,
        grain: 0.015,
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
        strength: 0.15,
        radius: 0.35,
        threshold: 1.40
      }),
      grade: Object.freeze({
        exposure: 1.05,
        contrast: 0.19,
        saturation: 1.08,
        vignette: 0.17,
        chroma: 0.00055,
        grain: 0.015,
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
        strength: 0.14,
        radius: 0.35,
        threshold: 1.42
      }),
      grade: Object.freeze({
        exposure: 1.06,
        contrast: 0.20,
        saturation: 1.08,
        vignette: 0.18,
        chroma: 0.00055,
        grain: 0.016,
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

  function buildProceduralFallbackPMREM(THREE, renderer) {
    if (!THREE || !renderer || !THREE.PMREMGenerator || !THREE.Scene || !THREE.Color) return null;
    const prevTarget = renderer.getRenderTarget ? renderer.getRenderTarget() : null;
    const prevToneMapping = renderer.toneMapping;
    const prevOutputEncoding = renderer.outputEncoding;
    const prevAutoClear = renderer.autoClear;
    const envScene = new THREE.Scene();
    envScene.background = new THREE.Color("#14171c");
    const pmremGen = new THREE.PMREMGenerator(renderer);
    const rt = pmremGen.fromScene(envScene, 0.04);
    pmremGen.dispose();
    if (renderer.setRenderTarget) renderer.setRenderTarget(prevTarget);
    renderer.toneMapping = prevToneMapping;
    renderer.outputEncoding = prevOutputEncoding;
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
        hdrTex.encoding = THREE.LinearEncoding;
        hdrTex.generateMipmaps = false;
        hdrTex.flipY = false;
        hdrTex.needsUpdate = true;

        const prevTarget = renderer.getRenderTarget ? renderer.getRenderTarget() : null;
        const prevToneMapping = renderer.toneMapping;
        const prevOutputEncoding = renderer.outputEncoding;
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
        renderer.outputEncoding = prevOutputEncoding;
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
      "\tfloat epiphanyPcssIgn( vec2 p ) {",
      "\t\treturn fract( 52.9829189 * fract( dot( p, vec2( 0.06711056, 0.00583715 ) ) ) );",
      "\t}",
      "\t"
    ].join("\n");

    const pcssBlock = [
      "#elif defined( SHADOWMAP_TYPE_PCF_SOFT )",
      "\t\t\t" + PCSS_MARKER,
      "\t\t\tvec2 texelSize = vec2( 1.0 ) / shadowMapSize;",
      "\t\t\tfloat rotAngle = epiphanyPcssIgn( gl_FragCoord.xy ) * 6.2831853;",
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
        uMaxDist: { value: 14.0 }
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
        "  vec3 dX = (abs(pR.z - centerPos.z) < abs(centerPos.z - pL.z)) ? (pR - centerPos) : (centerPos - pL);",
        "  vec3 dY = (abs(pU.z - centerPos.z) < abs(centerPos.z - pD.z)) ? (pU - centerPos) : (centerPos - pD);",
        "  vec3 n = cross(dX, dY);",
        "  float lenSq = dot(n, n);",
        "  if (lenSq < 1e-10) return vec3(0.0, 0.0, 1.0);",
        "  n *= inversesqrt(lenSq);",
        "  if (n.z < 0.0) n = -n;",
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
        "  vec3 dX = (abs(pR.z - centerPos.z) < abs(centerPos.z - pL.z)) ? (pR - centerPos) : (centerPos - pL);",
        "  vec3 dY = (abs(pU.z - centerPos.z) < abs(centerPos.z - pD.z)) ? (pU - centerPos) : (centerPos - pD);",
        "  vec3 n = cross(dX, dY);",
        "  float lenSq = dot(n, n);",
        "  if (lenSq < 1e-10) return vec3(0.0, 0.0, 1.0);",
        "  n *= inversesqrt(lenSq);",
        "  if (n.z < 0.0) n = -n;",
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
        "  vec3 dX = (dzR < dzL) ? (pR - centerPos) : (centerPos - pL);",
        "  vec3 dY = (dzU < dzD) ? (pU - centerPos) : (centerPos - pD);",
        "  vec3 normal = cross(dX, dY);",
        "  float lenSq = dot(normal, normal);",
        "  if (lenSq < 1e-10) {",
        "    gl_FragColor = baseSample;",
        "    return;",
        "  }",
        "  normal *= inversesqrt(lenSq);",
        "  if (normal.z < 0.0) normal = -normal;",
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

  function createBokehDofShader(THREE) {
    return {
      uniforms: {
        tDiffuse: { value: null },
        tDepth: { value: null },
        uTexelSize: { value: new THREE.Vector2(1 / 1280, 1 / 720) },
        uCameraNear: { value: 0.05 },
        uCameraFar: { value: 50.0 },
        uFocusDist: { value: 1.05 },
        uApertureRange: { value: 1.2 },
        uMaxBlur: { value: 0.90 },
        uMaxRadiusPx: { value: 5.2 },
        uNearScale: { value: 0.50 }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: [
        "uniform sampler2D tDiffuse;",
        "uniform sampler2D tDepth;",
        "uniform vec2 uTexelSize;",
        "uniform float uCameraNear;",
        "uniform float uCameraFar;",
        "uniform float uFocusDist;",
        "uniform float uApertureRange;",
        "uniform float uMaxBlur;",
        "uniform float uMaxRadiusPx;",
        "uniform float uNearScale;",
        "varying vec2 vUv;",
        "float linearizeDepth(float d) {",
        "  float zNdc = d * 2.0 - 1.0;",
        "  return (2.0 * uCameraNear * uCameraFar) / (uCameraFar + uCameraNear - zNdc * (uCameraFar - uCameraNear));",
        "}",
        "float computeCoC(float z) {",
        "  float raw = abs(z - uFocusDist) / max(z * uApertureRange, 0.001);",
        "  if (z < uFocusDist) raw *= uNearScale;",
        "  raw = max(0.0, raw - 0.045);",
        "  return clamp(raw, 0.0, uMaxBlur);",
        "}",
        "float ign(vec2 p) {",
        "  return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));",
        "}",
        "void main() {",
        "  vec4 centerSample = texture2D(tDiffuse, vUv);",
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
        uVignette: { value: 0.18 },
        uChroma: { value: 0.00055 },
        uGrain: { value: 0.016 },
        uTime: { value: 0.0 },
        uWarmth: { value: 0.0 },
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
        "uniform vec3 uShadowTint;",
        "uniform vec3 uHighlightTint;",
        "varying vec2 vUv;",
        "vec3 acesFilm(vec3 x) {",
        "  const float a = 2.51;",
        "  const float b = 0.03;",
        "  const float c = 2.43;",
        "  const float d = 0.59;",
        "  const float e = 0.14;",
        "  return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);",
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
        "  col = acesFilm(col);",
        "  float lum = dot(col, vec3(0.2126, 0.7152, 0.0722));",
        "  vec3 shTint = mix(uShadowTint, vec3(1.03, 0.985, 0.925), uWarmth);",
        "  vec3 hiTint = mix(uHighlightTint, vec3(1.07, 1.00, 0.90), uWarmth);",
        "  col *= mix(shTint, hiTint, smoothstep(0.10, 0.80, lum));",
        "  col = clamp(mix(col, col * col * (3.0 - 2.0 * col), uContrast), 0.0, 1.0);",
        "  float l2 = dot(col, vec3(0.2126, 0.7152, 0.0722));",
        "  col = clamp(mix(vec3(l2), col, uSaturation), 0.0, 1.0);",
        "  vec2 vc = centered * vec2(1.12, 1.0);",
        "  float vig = 1.0 - smoothstep(0.22, 0.95, dot(vc, vc) * 1.85) * uVignette;",
        "  col *= vig;",
        "  col = pow(max(col, vec3(0.0)), vec3(1.0 / 2.2));",
        "  float grainSeed = fract(uTime * 13.7) * 97.0;",
        "  float n = (hash12(gl_FragCoord.xy + grainSeed) - 0.5) * uGrain * (1.15 - 0.55 * l2);",
        "  col = clamp(col + vec3(n), 0.0, 1.0);",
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

    const pcssInstalled = installPcssContactShadows(THREE);

    const isGL2 = !!(renderer.capabilities && renderer.capabilities.isWebGL2);
    const hasHalfFloatMsaa = isGL2 && !!(
      renderer.extensions &&
      (renderer.extensions.get("EXT_color_buffer_float") || renderer.extensions.get("EXT_color_buffer_half_float"))
    );
    const rtType = hasHalfFloatMsaa ? THREE.HalfFloatType : THREE.UnsignedByteType;
    const maxDpr = typeof o.maxPixelRatio === "number" ? o.maxPixelRatio : 1.5;
    const pr = typeof o.pixelRatio === "number"
      ? o.pixelRatio
      : Math.min((typeof window !== "undefined" ? window.devicePixelRatio : 1) || 1, maxDpr);

    let viewW = Math.max(1, Math.round(o.width || (typeof window !== "undefined" ? window.innerWidth : 1280)));
    let viewH = Math.max(1, Math.round(o.height || (typeof window !== "undefined" ? window.innerHeight : 720)));
    let rtW = Math.max(1, Math.floor(viewW * pr));
    let rtH = Math.max(1, Math.floor(viewH * pr));
    let depthW = Math.max(1, Math.floor(rtW * 0.5));
    let depthH = Math.max(1, Math.floor(rtH * 0.5));

    const msaaTargetOpts = {
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      format: THREE.RGBAFormat,
      type: rtType,
      encoding: THREE.LinearEncoding,
      samples: 4
    };

    let msaaSamples = 0;
    let composerTarget;
    const threeRev = Number(THREE.REVISION) || 0;
    if (isGL2 && threeRev >= 138) {
      composerTarget = new THREE.WebGLRenderTarget(rtW, rtH, msaaTargetOpts);
      composerTarget.samples = 4;
      msaaSamples = 4;
    } else if (isGL2 && THREE.WebGLMultisampleRenderTarget) {
      composerTarget = new THREE.WebGLMultisampleRenderTarget(rtW, rtH, msaaTargetOpts);
      composerTarget.samples = 4;
      msaaSamples = 4;
    } else if (isGL2) {
      composerTarget = new THREE.WebGLRenderTarget(rtW, rtH, msaaTargetOpts);
      composerTarget.samples = 4;
      msaaSamples = 4;
    } else {
      composerTarget = new THREE.WebGLRenderTarget(rtW, rtH, msaaTargetOpts);
      msaaSamples = 0;
    }

    const composer = new THREE.EffectComposer(renderer, composerTarget);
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

    // Renderer must output linear HDR so DSLRGradePass performs the sole ACESFilmic + Linear->sRGB transform
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.outputEncoding = THREE.LinearEncoding;

    let currentFocusDist = dofCfg.focusDistance;
    let targetFocusDist = dofCfg.focusDistance;
    let currentAperture = dofCfg.apertureRange;
    let targetAperture = dofCfg.apertureRange;
    let disposed = false;
    const hiddenForDepth = [];
    const traverseStack = [];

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

    function renderDepthPrePass() {
      if (!depthTarget || !depthOverrideMaterial) return;
      if (!ssaoPass.enabled && !ssrPass.enabled && !dofPass.enabled) return;

      hiddenForDepth.length = 0;
      if (Array.isArray(scene.children)) {
        traverseStack.length = 0;
        for (let i = 0; i < scene.children.length; i++) {
          traverseStack.push(scene.children[i]);
        }
        while (traverseStack.length > 0) {
          const obj = traverseStack.pop();
          if (!obj || !obj.visible) continue;
          if (isNonDepthOccluder(obj)) {
            obj.visible = false;
            hiddenForDepth.push(obj);
          } else if (obj.children && obj.children.length > 0) {
            for (let c = 0; c < obj.children.length; c++) {
              traverseStack.push(obj.children[c]);
            }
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
      const prevBg = scene.background;
      const prevFog = scene.fog;
      const prevOverride = scene.overrideMaterial;
      const prevAutoClear = renderer.autoClear;
      const prevTarget = renderer.getRenderTarget();

      if (renderer.shadowMap) renderer.shadowMap.enabled = false;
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
      renderer.autoClear = prevAutoClear;
      renderer.setRenderTarget(prevTarget);

      for (let i = 0; i < hiddenForDepth.length; i++) {
        hiddenForDepth[i].visible = true;
      }
      hiddenForDepth.length = 0;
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
      return {
        preset: presetCfg.name,
        msaaSamples: msaaSamples,
        ssaoEnabled: !!ssaoPass.enabled,
        ssaoBilateralReady: !!supportsBilateralSsao,
        ssrEnabled: !!ssrPass.enabled,
        pcssInstalled: !!pcssInstalled,
        dofEnabled: !!dofPass.enabled,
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
        grain: Number(gradePass.uniforms.uGrain.value.toFixed(4))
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

    function setFocusImmediate(dist, aperture) {
      setFocus(dist, aperture);
      currentFocusDist = targetFocusDist;
      currentAperture = targetAperture;
      dofPass.uniforms.uFocusDist.value = currentFocusDist;
      dofPass.uniforms.uApertureRange.value = currentAperture;
      syncDiagnostics();
    }

    function updateAutoFocus(dt, nextTargetDist) {
      if (typeof nextTargetDist === "number" && isFinite(nextTargetDist)) {
        targetFocusDist = clamp(nextTargetDist, 0.28, 65.0);
      }
      const stepDt = typeof dt === "number" && dt > 0 ? Math.min(dt, 0.1) : 0.016;
      const alpha = 1.0 - Math.exp(-stepDt * 5.8);
      currentFocusDist += (targetFocusDist - currentFocusDist) * alpha;
      currentAperture += (targetAperture - currentAperture) * alpha;
    }

    function setGradeParams(params) {
      if (!params) return;
      if (typeof params.exposure === "number") gradePass.uniforms.uExposure.value = params.exposure;
      if (typeof params.warmth === "number") gradePass.uniforms.uWarmth.value = params.warmth;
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
      if (bloomPass && bloomPass.resolution) {
        bloomPass.resolution.set(Math.max(1, Math.floor(viewW * 0.5)), Math.max(1, Math.floor(viewH * 0.5)));
      }
    }

    function render(dt, elapsed) {
      if (disposed) return;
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
      renderDepthPrePass();
      renderBilateralSsaoPass();
      composer.render(dt);
      syncDiagnostics();
    }

    function dispose() {
      if (disposed) return;
      disposed = true;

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
      photoIbl: photoIblHandle,
      render: render,
      setSize: setSize,
      setFocus: setFocus,
      setFocusImmediate: setFocusImmediate,
      updateAutoFocus: updateAutoFocus,
      setGradeParams: setGradeParams,
      setEnabled: setEnabled,
      getStatus: getStatus,
      syncDiagnostics: syncDiagnostics,
      dispose: dispose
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
    applyCleanShadowBias: applyCleanShadowBias,
    installPcssContactShadows: installPcssContactShadows,
    createSsrShader: createSsrShader,
    applyMaxAnisotropy: applyMaxAnisotropy,
    upgradeStandardToPhysical: upgradeStandardToPhysical,
    createCameraOpticsPipeline: createCameraOpticsPipeline
  };
});
