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

  const IBL_PRESETS = Object.freeze({
    garage: Object.freeze({
      preset: "garage",
      url: "assets/ibl/ibl_garage_night.webp",
      hdrBoost: 7.5
    }),
    depot_lot: Object.freeze({
      preset: "depot_lot",
      url: "assets/ibl/ibl_depot_sunrise.webp",
      hdrBoost: 8.5
    }),
    boardroom: Object.freeze({
      preset: "boardroom",
      url: "assets/ibl/ibl_detroit_boardroom.webp",
      hdrBoost: 6.5
    }),
    factory: Object.freeze({
      preset: "factory",
      url: "assets/ibl/ibl_factory_floor.webp",
      hdrBoost: 9.0
    })
  });

  function clamp(v, lo, hi) {
    return v < lo ? lo : (v > hi ? hi : v);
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

    let envRT = null;
    let fallbackRT = null;
    let disposed = false;
    let loaded = false;
    let activeImg = null;
    const prevEnv = scene ? scene.environment : null;

    function dispose() {
      if (disposed) return;
      disposed = true;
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
      get envRT() { return envRT; },
      get texture() { return envRT ? envRT.texture : null; },
      get loaded() { return loaded; },
      isLoaded: function () { return loaded && !disposed && !!envRT; },
      dispose: dispose
    };

    if (!THREE || !renderer || !scene || !THREE.DataTexture || !THREE.PMREMGenerator) {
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
      let hdrTex = null;
      let pmremGen = null;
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
            floatArray[di] = Math.pow(sr, 2.2) * gain;
            floatArray[di + 1] = Math.pow(sg, 2.2) * gain;
            floatArray[di + 2] = Math.pow(sb, 2.2) * gain;
            floatArray[di + 3] = 1.0;
          }
        }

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

        if (!scene.userData) scene.userData = {};
        scene.userData.__photoIblTex = envRT.texture;
        scene.userData.__photoIblPreset = presetName;
        scene.environment = envRT.texture;

        if (typeof globalThis !== "undefined") {
          if (!globalThis.__epiphanyLookdev) {
            globalThis.__epiphanyLookdev = {
              preset: presetName,
              photoIblLoaded: true,
              iblPreset: presetName
            };
          } else if (!globalThis.__epiphanyLookdev.preset || globalThis.__epiphanyLookdev.preset === presetName) {
            globalThis.__epiphanyLookdev.photoIblLoaded = true;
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

  function applyCleanShadowBias(light, size, opts) {
    if (!light || !light.shadow) return light;
    const o = opts || {};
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

  function createSsaoShader(THREE) {
    return {
      uniforms: {
        tDiffuse: { value: null },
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
        "uniform sampler2D tDiffuse;",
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
        "vec3 getViewPos(vec2 uv) {",
        "  vec2 cuv = clamp(uv, vec2(0.001), vec2(0.999));",
        "  float z = linearizeDepth(texture2D(tDepth, cuv).r);",
        "  vec2 ndc = cuv * 2.0 - 1.0;",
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
        "float ign(vec2 p) {",
        "  return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));",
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
        "  vec2 ndc = vUv * 2.0 - 1.0;",
        "  vec3 centerPos = vec3(ndc.x * uAspect * uTanHalfFov * centerZ, ndc.y * uTanHalfFov * centerZ, -centerZ);",
        "  vec3 normal = reconstructNormal(vUv, centerPos);",
        "  float projRadius = (uRadius / max(centerZ, 0.14)) / max(uTanHalfFov * 2.0, 0.1);",
        "  float ssRadius = clamp(projRadius, uDepthTexelSize.y * 1.75, 0.046);",
        "  float randAngle = ign(gl_FragCoord.xy) * 6.2831853;",
        "  float occ = 0.0;",
        "  for (int i = 0; i < 12; i++) {",
        "    float fi = float(i);",
        "    float r = sqrt((fi + 0.5) / 12.0) * ssRadius;",
        "    float theta = fi * 2.39996323 + randAngle;",
        "    vec2 sUv = vUv + vec2(cos(theta) / max(uAspect, 0.2), sin(theta)) * r;",
        "    vec3 sPos = getViewPos(sUv);",
        "    vec3 v = sPos - centerPos;",
        "    float dist2 = dot(v, v);",
        "    float dist = sqrt(dist2 + 1e-6);",
        "    float ndotv = dot(normal, v) / dist;",
        "    float rangeFade = 1.0 - smoothstep(uRadius * 0.42, uRadius * 1.45, dist);",
        "    float atten = 1.0 / (1.0 + dist2 * 1.35);",
        "    occ += max(0.0, ndotv - uBias) * rangeFade * atten;",
        "  }",
        "  float rawAo = clamp((occ / 12.0) * 3.05, 0.0, 1.0);",
        "  float distFade = 1.0 - smoothstep(uMaxDist * 0.65, uMaxDist, centerZ);",
        "  float ao = 1.0 - clamp(rawAo * uStrength * distFade, 0.0, 0.68);",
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

    // Pass 1: Real Depth-Based SSAO / Horizon Crevice Darkening
    const ssaoCfg = Object.assign({}, presetCfg.ssao, ov.ssao || {});
    const ssaoPass = new THREE.ShaderPass(createSsaoShader(THREE));
    ssaoPass.enabled = !!(supportsDepthTexture && ssaoCfg.enabled);
    ssaoPass.uniforms.tDepth.value = depthTexture;
    ssaoPass.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
    ssaoPass.uniforms.uStrength.value = ssaoCfg.strength;
    ssaoPass.uniforms.uRadius.value = ssaoCfg.radius;
    ssaoPass.uniforms.uBias.value = ssaoCfg.bias;
    ssaoPass.uniforms.uMaxDist.value = ssaoCfg.maxDist;
    composer.addPass(ssaoPass);

    // Pass 2: Real Physical 35mm Circular Bokeh Depth-of-Field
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
        hdrBoost: iblOpts.hdrBoost,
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

      dofPass.uniforms.uCameraNear.value = near;
      dofPass.uniforms.uCameraFar.value = far;
      dofPass.uniforms.uFocusDist.value = currentFocusDist;
      dofPass.uniforms.uApertureRange.value = currentAperture;
    }

    function renderDepthPrePass() {
      if (!depthTarget || !depthOverrideMaterial) return;
      if (!ssaoPass.enabled && !dofPass.enabled) return;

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

    function getStatus() {
      return {
        preset: presetCfg.name,
        msaaSamples: msaaSamples,
        ssaoEnabled: !!ssaoPass.enabled,
        dofEnabled: !!dofPass.enabled,
        bloomEnabled: !!(bloomPass && bloomPass.enabled),
        depthReady: !!depthTarget,
        photoIblLoaded: !!(photoIblHandle && photoIblHandle.isLoaded()),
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
      ssaoPass.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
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
      if (ssaoPass && ssaoPass.material && ssaoPass.material.dispose) {
        ssaoPass.material.dispose();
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
    expandSrgbPixelToHdrLinear: expandSrgbPixelToHdrLinear,
    getPreset: getPreset,
    getIblPreset: getIblPreset,
    loadPhotographicIBL: loadPhotographicIBL,
    applyCleanShadowBias: applyCleanShadowBias,
    applyMaxAnisotropy: applyMaxAnisotropy,
    upgradeStandardToPhysical: upgradeStandardToPhysical,
    createCameraOpticsPipeline: createCameraOpticsPipeline
  };
});
