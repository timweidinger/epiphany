/*
 * Epiphany Dedicated Multi-Layer Anti-Aliasing Engine (Round 15)
 * 1. Max hardware MSAA (up to 8x WebGL2) routed strictly to 3D RenderPass with 0x post buffers.
 * 2. Tokuyoshi & Kaplanyan (2019) screen-space normal-variance Specular AA (roughness + clearcoat).
 * 3. Halton(2,3) 8-sample jitter + depth-reprojected Karis YCoCg variance-clipped TAA (PT-gated).
 * 4. Post-tonemap 3-pass Analytic SMAA 1x + edge-guarded FidelityFX CAS sharpening.
 * 5. Trilinear mipmap + 16x anisotropy texture audit & directional shadow texel-snapping.
 * 6. Crisp transmission: clear glass (lens, sight glass, windows) samples the scene behind it at full
 *    resolution instead of three's bicubic mip blur, so dials and labels behind glass stay sharp.
 * 7. Sharp readable maps: dials, labels, screens and charts sample their color map one mip level
 *    sharper (the TAA jitter and 16x anisotropy absorb the extra detail), so print keeps its weight.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.EPIPHANY_AA = api;
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  const SPECULAR_AA_MARKER = "/* EPIPHANY_SPECULAR_AA_R15 */";
  const CRISP_TRANSMISSION_MARKER = "/* EPIPHANY_CRISP_TRANSMISSION_R17 */";
  const SHARP_MAP_MARKER = "/* EPIPHANY_SHARP_MAP_R17 */";
  const SHARP_MAP_DEFINE = "EPIPHANY_SHARP_MAP";
  const SHARP_MAP_LOD_BIAS = "-1.0";
  // Surfaces the player reads up close. Matched against the material, color-map and mesh names.
  // Scene code can also opt a material or texture in with userData.readable = true.
  const READABLE_NAME_RE = /dial|label|lcd|chart|blueprint|screen|placard|signage|hmi|keypad|badge|decal|sticker|nameplate|clipboard|binder_cover|pickup_plate|work_order|andon|scada|cap_16psi|oil_cap|serpentine|readable/i;
  const NOT_READABLE_NAME_RE = /stain|grime|drip|contact_ao/i;

  const HALTON_8 = Object.freeze([
    Object.freeze([0.0, 1 / 3 - 0.5]),
    Object.freeze([-0.25, 2 / 3 - 0.5]),
    Object.freeze([0.25, 1 / 9 - 0.5]),
    Object.freeze([-0.375, 4 / 9 - 0.5]),
    Object.freeze([0.125, 7 / 9 - 0.5]),
    Object.freeze([-0.125, 2 / 9 - 0.5]),
    Object.freeze([0.375, 5 / 9 - 0.5]),
    Object.freeze([-0.4375, 8 / 9 - 0.5])
  ]);

  const ALL_MATERIAL_TEX_KEYS = Object.freeze([
    "map", "normalMap", "roughnessMap", "metalnessMap", "aoMap", "bumpMap",
    "emissiveMap", "alphaMap", "clearcoatMap", "clearcoatNormalMap",
    "clearcoatRoughnessMap", "sheenColorMap", "sheenRoughnessMap",
    "specularColorMap", "specularIntensityMap"
  ]);

  const FULLSCREEN_VERTEX = `varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}`;

  function clamp(v, lo, hi) {
    return v < lo ? lo : (v > hi ? hi : v);
  }

  function isPowerOfTwo(n) {
    return typeof n === "number" && n > 0 && (n & (n - 1)) === 0;
  }

  function probeMaxMsaaSamples(renderer, isGL2Override) {
    const isGL2 = typeof isGL2Override === "boolean"
      ? isGL2Override
      : !!(renderer && renderer.capabilities && renderer.capabilities.isWebGL2);
    if (!isGL2) return 0;
    let hwMax = 4;
    try {
      const gl = renderer && typeof renderer.getContext === "function" ? renderer.getContext() : null;
      if (gl && typeof gl.getParameter === "function" && typeof gl.MAX_SAMPLES === "number") {
        const queried = gl.getParameter(gl.MAX_SAMPLES);
        if (typeof queried === "number" && isFinite(queried) && queried >= 2) hwMax = queried;
      }
    } catch (_e) {
      hwMax = 4;
    }
    return Math.min(8, Math.max(4, hwMax));
  }

  function resolvePixelRatio(opts) {
    const o = opts || {};
    if (typeof o.pixelRatio === "number" && isFinite(o.pixelRatio) && o.pixelRatio > 0) {
      return o.pixelRatio;
    }
    const maxDpr = typeof o.maxPixelRatio === "number" && isFinite(o.maxPixelRatio) ? o.maxPixelRatio : 2;
    const dpr = (typeof window !== "undefined" && window.devicePixelRatio) ? window.devicePixelRatio : 1;
    return Math.min(dpr, maxDpr);
  }

  function installSpecularAA(THREE, opts) {
    const T = THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    if (!T || !T.ShaderChunk || typeof T.ShaderChunk.lights_physical_fragment !== "string") {
      return false;
    }
    const chunk = T.ShaderChunk.lights_physical_fragment;
    if (T.ShaderChunk.__epiphanySpecularAAInstalled || chunk.indexOf(SPECULAR_AA_MARKER) !== -1) {
      T.ShaderChunk.__epiphanySpecularAAInstalled = true;
      return true;
    }

    const o = opts || {};
    const vScale = (typeof o.varianceScale === "number" ? clamp(o.varianceScale, 0.05, 0.6) : 0.22).toFixed(3);
    const maxVar = (typeof o.maxVariance === "number" ? clamp(o.maxVariance, 0.04, 0.35) : 0.18).toFixed(3);

    const anchor = "material.roughness = min( material.roughness, 1.0 );";
    const anchorIdx = chunk.indexOf(anchor);
    if (anchorIdx === -1) return false;

    const specAABlock = `${anchor}
${SPECULAR_AA_MARKER}
vec3 aaDndu = dFdx( normal );
vec3 aaDndv = dFdy( normal );
float aaSigma2 = clamp( ${vScale} * ( dot( aaDndu, aaDndu ) + dot( aaDndv, aaDndv ) ), 0.0, ${maxVar} );
material.roughness = sqrt( clamp( material.roughness * material.roughness + aaSigma2, 0.002025, 1.0 ) );`;

    let patched = chunk.slice(0, anchorIdx) + specAABlock + chunk.slice(anchorIdx + anchor.length);

    const ccAnchor = "material.clearcoatRoughness = min( material.clearcoatRoughness, 1.0 );";
    const ccIdx = patched.indexOf(ccAnchor);
    if (ccIdx !== -1) {
      const ccBlock = `${ccAnchor}
vec3 aaCcDndu = dFdx( clearcoatNormal );
vec3 aaCcDndv = dFdy( clearcoatNormal );
float aaCcSigma2 = clamp( ${vScale} * ( dot( aaCcDndu, aaCcDndu ) + dot( aaCcDndv, aaCcDndv ) ), 0.0, ${maxVar} );
material.clearcoatRoughness = sqrt( clamp( material.clearcoatRoughness * material.clearcoatRoughness + aaCcSigma2, 0.002025, 1.0 ) );`;
      patched = patched.slice(0, ccIdx) + ccBlock + patched.slice(ccIdx + ccAnchor.length);
    }

    T.ShaderChunk.lights_physical_fragment = patched;
    T.ShaderChunk.__epiphanySpecularAAInstalled = true;
    return true;
  }

  // three r187 reads everything behind a transmissive surface through a bicubic B-spline lookup of a
  // mipmapped copy of the frame. Its roughness floor (0.0525) puts even polished glass at LOD ~0.57 on
  // a 1920 px target, which smears text behind a gauge lens. Below LOD 1 this samples LOD 0 bilinearly
  // (one exact resample) and fades into the stock blur only as real roughness approaches.
  function installCrispTransmission(THREE) {
    const T = THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    if (!T || !T.ShaderChunk || typeof T.ShaderChunk.transmission_pars_fragment !== "string") return false;
    const chunk = T.ShaderChunk.transmission_pars_fragment;
    if (chunk.indexOf(CRISP_TRANSMISSION_MARKER) !== -1) return true;
    const anchor = "return textureBicubic( transmissionSamplerMap, fragCoord.xy, lod );";
    const idx = chunk.indexOf(anchor);
    if (idx === -1) return false;
    const block = `${CRISP_TRANSMISSION_MARKER}
		if ( lod < 1.0 ) {
			vec4 crispSample = textureLod( transmissionSamplerMap, fragCoord.xy, 0.0 );
			float softMix = smoothstep( 0.72, 1.0, lod );
			if ( softMix <= 0.0 ) return crispSample;
			return mix( crispSample, textureBicubic( transmissionSamplerMap, fragCoord.xy, 1.0 ), softMix );
		}
		${anchor}`;
    T.ShaderChunk.transmission_pars_fragment = chunk.slice(0, idx) + block + chunk.slice(idx + anchor.length);
    return true;
  }

  // Trilinear filtering blends in the next-smaller mip, which averages thin ink strokes with the paper
  // around them: a 3 px stroke loses its black core and reads as thin gray. Materials tagged with the
  // EPIPHANY_SHARP_MAP define sample their color and emissive maps with a negative LOD bias instead.
  function installSharpMapBias(THREE) {
    const T = THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    if (!T || !T.ShaderChunk) return false;
    const patches = [
      ["map_fragment", "vec4 sampledDiffuseColor = texture2D( map, vMapUv );", "vec4 sampledDiffuseColor = texture2D( map, vMapUv, " + SHARP_MAP_DEFINE + " );"],
      ["emissivemap_fragment", "vec4 emissiveColor = texture2D( emissiveMap, vEmissiveMapUv );", "vec4 emissiveColor = texture2D( emissiveMap, vEmissiveMapUv, " + SHARP_MAP_DEFINE + " );"]
    ];
    let installed = 0;
    for (let i = 0; i < patches.length; i++) {
      const chunk = T.ShaderChunk[patches[i][0]];
      if (typeof chunk !== "string") continue;
      if (chunk.indexOf(SHARP_MAP_MARKER) !== -1) { installed++; continue; }
      const idx = chunk.indexOf(patches[i][1]);
      if (idx === -1) continue;
      const block = `${SHARP_MAP_MARKER}
	#ifdef ${SHARP_MAP_DEFINE}
		${patches[i][2]}
	#else
		${patches[i][1]}
	#endif`;
      T.ShaderChunk[patches[i][0]] = chunk.slice(0, idx) + block + chunk.slice(idx + patches[i][1].length);
      installed++;
    }
    return installed > 0;
  }

  function isReadableSurface(node, mat) {
    if (!mat || (!mat.map && !mat.emissiveMap)) return false;
    const tex = mat.map || mat.emissiveMap;
    if ((mat.userData && mat.userData.readable === true) || (tex.userData && tex.userData.readable === true)) return true;
    const names = (mat.name || "") + "|" + (tex.name || "") + "|" + ((node && node.name) || "");
    return READABLE_NAME_RE.test(names) && !NOT_READABLE_NAME_RE.test(names);
  }

  // Tags a readable material once. Returns true when the material was newly tagged.
  function tagReadableMaterial(node, mat) {
    if (!mat || !mat.userData || mat.userData.__epiphanySharpMapChecked) return false;
    mat.userData.__epiphanySharpMapChecked = true;
    if (!isReadableSurface(node, mat)) return false;
    if (!mat.defines) mat.defines = {};
    mat.defines[SHARP_MAP_DEFINE] = SHARP_MAP_LOD_BIAS;
    mat.needsUpdate = true;
    return true;
  }

  function auditSceneTextures(rootObj, renderer, THREE) {
    const T = THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    let maxAniso = 8;
    const isGL2 = !!(renderer && renderer.capabilities && renderer.capabilities.isWebGL2);
    if (renderer && renderer.capabilities && typeof renderer.capabilities.getMaxAnisotropy === "function") {
      maxAniso = Math.min(16, Math.max(1, renderer.capabilities.getMaxAnisotropy()));
    }
    if (!rootObj) return { maxAnisotropy: maxAniso, auditedTextures: 0 };

    const seen = typeof Set !== "undefined" ? new Set() : null;
    let audited = 0;
    let readableTagged = 0;

    function applyTex(tex) {
      if (!tex || typeof tex !== "object") return;
      if (seen) {
        if (seen.has(tex)) return;
        seen.add(tex);
      }
      if (tex.isDepthTexture || tex.isRenderTargetTexture || tex.isCubeTexture || tex.isData3DTexture) return;
      let changed = false;
      if (tex.anisotropy !== maxAniso) {
        tex.anisotropy = maxAniso;
        changed = true;
      }
      const canMipmap = !tex.isDataTexture && !tex.isCompressedTexture && !tex.isVideoTexture;
      if (canMipmap && T && typeof T.LinearMipmapLinearFilter === "number") {
        const img = tex.image;
        const w = img ? (img.width || img.naturalWidth || 0) : 0;
        const h = img ? (img.height || img.naturalHeight || 0) : 0;
        const potOk = isGL2 || (w > 0 && h > 0 && isPowerOfTwo(w) && isPowerOfTwo(h)) || !img;
        if (potOk) {
          if (tex.generateMipmaps !== true) { tex.generateMipmaps = true; changed = true; }
          if (tex.minFilter !== T.LinearMipmapLinearFilter) { tex.minFilter = T.LinearMipmapLinearFilter; changed = true; }
          if (typeof T.LinearFilter === "number" && tex.magFilter !== T.LinearFilter) { tex.magFilter = T.LinearFilter; changed = true; }
        }
      }
      if (changed) tex.needsUpdate = true;
      audited++;
    }

    function applyMat(mat) {
      if (!mat) return;
      for (let i = 0; i < ALL_MATERIAL_TEX_KEYS.length; i++) {
        const tex = mat[ALL_MATERIAL_TEX_KEYS[i]];
        if (tex) applyTex(tex);
      }
    }

    if (typeof rootObj.traverse === "function") {
      rootObj.traverse(function (node) {
        if (!node || !node.material) return;
        const mats = Array.isArray(node.material) ? node.material : [node.material];
        for (let i = 0; i < mats.length; i++) {
          applyMat(mats[i]);
          if (tagReadableMaterial(node, mats[i])) readableTagged++;
        }
      });
    } else if (rootObj.isMaterial || rootObj.map || rootObj.normalMap) {
      applyMat(rootObj);
    } else if (rootObj.isTexture) {
      applyTex(rootObj);
    }

    return { maxAnisotropy: maxAniso, auditedTextures: audited, readableTagged: readableTagged };
  }

  function snapDirectionalShadows(scene, THREE) {
    if (!scene || typeof scene.traverse !== "function") return 0;
    const T = THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    let snappedCount = 0;

    scene.traverse(function (obj) {
      if (!obj || !obj.isDirectionalLight || !obj.castShadow || !obj.shadow || !obj.shadow.camera) return;
      const cam = obj.shadow.camera;
      if (!cam.isOrthographicCamera) return;
      const mapSize = obj.shadow.mapSize;
      const mapW = mapSize && mapSize.x > 0 ? mapSize.x : 2048;
      const mapH = mapSize && mapSize.y > 0 ? mapSize.y : 2048;

      if (!cam.userData) cam.userData = {};
      if (!cam.userData.__aaBaseFrustum) {
        cam.userData.__aaBaseFrustum = { left: cam.left, right: cam.right, top: cam.top, bottom: cam.bottom };
      }
      const base = cam.userData.__aaBaseFrustum;
      const frustumW = base.right - base.left;
      const frustumH = base.top - base.bottom;
      if (!(frustumW > 0 && frustumH > 0)) return;

      const texelW = frustumW / mapW;
      const texelH = frustumH / mapH;
      if (typeof cam.updateMatrixWorld === "function") cam.updateMatrixWorld();

      const invMat = cam.matrixWorldInverse && cam.matrixWorldInverse.elements;
      if (invMat && invMat.length >= 16) {
        const remX = invMat[12] - Math.round(invMat[12] / texelW) * texelW;
        const remY = invMat[13] - Math.round(invMat[13] / texelH) * texelH;
        const nextLeft = base.left + remX;
        const nextTop = base.top + remY;
        if (Math.abs(cam.left - nextLeft) > 1e-6 || Math.abs(cam.top - nextTop) > 1e-6) {
          cam.left = nextLeft;
          cam.right = base.right + remX;
          cam.top = nextTop;
          cam.bottom = base.bottom + remY;
          if (typeof cam.updateProjectionMatrix === "function") cam.updateProjectionMatrix();
        }
      } else if (T && T.Vector3 && obj.position) {
        obj.position.x = Math.round(obj.position.x / texelW) * texelW;
        obj.position.z = Math.round(obj.position.z / texelH) * texelH;
      }
      snappedCount++;
    });

    return snappedCount;
  }

  function createTaaResolveShader(THREE) {
    return {
      uniforms: {
        tCurrent: { value: null },
        tHistory: { value: null },
        tDepth: { value: null },
        uTexelSize: { value: new THREE.Vector2(1 / 1280, 1 / 854) },
        uDepthTexelSize: { value: new THREE.Vector2(1 / 640, 1 / 427) },
        uInvViewProj: { value: new THREE.Matrix4() },
        uPrevViewProj: { value: new THREE.Matrix4() },
        uHasDepth: { value: 1.0 },
        uResetHistory: { value: 1.0 },
        uCamMotion: { value: 0.0 },
        uBlendBase: { value: 0.86 },
        uVarianceGamma: { value: 1.18 }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: `uniform sampler2D tCurrent;
uniform sampler2D tHistory;
uniform sampler2D tDepth;
uniform vec2 uTexelSize;
uniform vec2 uDepthTexelSize;
uniform mat4 uInvViewProj;
uniform mat4 uPrevViewProj;
uniform float uHasDepth;
uniform float uResetHistory;
uniform float uCamMotion;
uniform float uBlendBase;
uniform float uVarianceGamma;
varying vec2 vUv;

float lumaHdr(vec3 c) { return dot(max(c, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722)); }
vec3 karisForward(vec3 c) { vec3 cl = max(c, vec3(0.0)); return cl / (1.0 + lumaHdr(cl)); }
vec3 karisInverse(vec3 c) { vec3 cl = clamp(c, vec3(0.0), vec3(0.998)); return cl / max(1.0 - lumaHdr(cl), 0.002); }
vec3 rgbToYCoCg(vec3 c) {
  return vec3(dot(c, vec3(0.25, 0.50, 0.25)), dot(c, vec3(0.50, 0.00, -0.50)), dot(c, vec3(-0.25, 0.50, -0.25)));
}
vec3 yCoCgToRgb(vec3 c) {
  float tmp = c.x - c.z;
  return max(vec3(tmp + c.y, c.x + c.z, tmp - c.y), vec3(0.0));
}

vec3 sampleHistoryCatmullRom(vec2 uv) {
  vec2 texSize = vec2(1.0) / uTexelSize;
  vec2 samplePos = uv * texSize;
  vec2 tc1 = floor(samplePos - 0.5) + 0.5;
  vec2 f = samplePos - tc1;
  vec2 f2 = f * f;
  vec2 f3 = f2 * f;
  vec2 w0 = f2 - 0.5 * (f3 + f);
  vec2 w1 = 1.5 * f3 - 2.5 * f2 + 1.0;
  vec2 w3 = 0.5 * (f3 - f2);
  vec2 w2 = 1.0 - w0 - w1 - w3;
  vec2 w12 = w1 + w2;
  vec2 tc0 = (tc1 - 1.0) * uTexelSize;
  vec2 tc3 = (tc1 + 2.0) * uTexelSize;
  vec2 tc12 = (tc1 + w2 / max(w12, vec2(1e-4))) * uTexelSize;
  vec3 s0 = karisForward(texture2D(tHistory, clamp(vec2(tc12.x, tc0.y), vec2(0.0005), vec2(0.9995))).rgb);
  vec3 s1 = karisForward(texture2D(tHistory, clamp(vec2(tc0.x, tc12.y), vec2(0.0005), vec2(0.9995))).rgb);
  vec3 s2 = karisForward(texture2D(tHistory, clamp(vec2(tc12.x, tc12.y), vec2(0.0005), vec2(0.9995))).rgb);
  vec3 s3 = karisForward(texture2D(tHistory, clamp(vec2(tc3.x, tc12.y), vec2(0.0005), vec2(0.9995))).rgb);
  vec3 s4 = karisForward(texture2D(tHistory, clamp(vec2(tc12.x, tc3.y), vec2(0.0005), vec2(0.9995))).rgb);
  float cw0 = w12.x * w0.y, cw1 = w0.x * w12.y, cw2 = w12.x * w12.y, cw3 = w3.x * w12.y, cw4 = w12.x * w3.y;
  return max((s0 * cw0 + s1 * cw1 + s2 * cw2 + s3 * cw3 + s4 * cw4) / max(cw0 + cw1 + cw2 + cw3 + cw4, 1e-4), vec3(0.0));
}

float sampleClosestDepth(vec2 uv) {
  vec2 d = uDepthTexelSize;
  float c = texture2D(tDepth, uv).r;
  float l = texture2D(tDepth, clamp(uv - vec2(d.x, 0.0), vec2(0.001), vec2(0.999))).r;
  float r = texture2D(tDepth, clamp(uv + vec2(d.x, 0.0), vec2(0.001), vec2(0.999))).r;
  float b = texture2D(tDepth, clamp(uv - vec2(0.0, d.y), vec2(0.001), vec2(0.999))).r;
  float t = texture2D(tDepth, clamp(uv + vec2(0.0, d.y), vec2(0.001), vec2(0.999))).r;
  return min(c, min(min(l, r), min(b, t)));
}

void main() {
  vec4 currRaw = texture2D(tCurrent, vUv);
  if (uResetHistory > 0.5) { gl_FragColor = currRaw; return; }

  vec2 prevUv = vUv;
  if (uCamMotion > 0.0005 && uHasDepth > 0.5) {
    float zNdc = min(sampleClosestDepth(vUv), 0.9998) * 2.0 - 1.0;
    vec4 worldPos = uInvViewProj * vec4(vUv * 2.0 - 1.0, zNdc, 1.0);
    worldPos /= max(abs(worldPos.w), 1e-5) * sign(worldPos.w + 1e-7);
    vec4 prevClip = uPrevViewProj * worldPos;
    prevUv = (prevClip.xy / max(abs(prevClip.w), 1e-5)) * 0.5 + 0.5;
  }
  if (prevUv.x < 0.001 || prevUv.x > 0.999 || prevUv.y < 0.001 || prevUv.y > 0.999) {
    gl_FragColor = currRaw;
    return;
  }

  vec3 m1 = vec3(0.0), m2 = vec3(0.0), boxMin = vec3(1e5), boxMax = vec3(-1e5);
  vec3 centerK = karisForward(currRaw.rgb);
  for (int dy = -1; dy <= 1; dy++) {
    for (int dx = -1; dx <= 1; dx++) {
      vec2 sUv = clamp(vUv + vec2(float(dx), float(dy)) * uTexelSize, vec2(0.0005), vec2(0.9995));
      vec3 sy = rgbToYCoCg(karisForward(texture2D(tCurrent, sUv).rgb));
      m1 += sy; m2 += sy * sy;
      boxMin = min(boxMin, sy); boxMax = max(boxMax, sy);
    }
  }
  vec3 meanY = m1 * (1.0 / 9.0);
  vec3 stdY = sqrt(max(m2 * (1.0 / 9.0) - meanY * meanY, vec3(0.0)));
  float gamma = mix(uVarianceGamma, 0.92, clamp(uCamMotion, 0.0, 1.0));
  vec3 aabbMin = max(boxMin, meanY - stdY * gamma);
  vec3 aabbMax = min(boxMax, meanY + stdY * gamma);

  vec3 histK = (uCamMotion > 0.0005) ? sampleHistoryCatmullRom(prevUv) : karisForward(texture2D(tHistory, prevUv).rgb);
  vec3 histY = rgbToYCoCg(histK);
  vec3 clampedHistY = clamp(histY, aabbMin, aabbMax);
  float clampDist = length(histY - clampedHistY);
  float uvVelPx = length((prevUv - vUv) / uTexelSize);
  float blend = clamp(uBlendBase - clamp(uvVelPx * 0.035, 0.0, 0.36) - clamp(clampDist * 3.8, 0.0, 0.32) - uCamMotion * 0.16, 0.12, uBlendBase);
  gl_FragColor = vec4(karisInverse(mix(centerK, yCoCgToRgb(clampedHistY), blend)), currRaw.a);
}`,
      depthWrite: false,
      depthTest: false
    };
  }

  function createSmaaEdgeShader(THREE) {
    return {
      uniforms: {
        tDiffuse: { value: null },
        uTexelSize: { value: new THREE.Vector2(1 / 1280, 1 / 854) },
        uEdgeThreshold: { value: 0.048 }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: `uniform sampler2D tDiffuse;
uniform vec2 uTexelSize;
uniform float uEdgeThreshold;
varying vec2 vUv;

float colorDelta(vec3 a, vec3 b) { vec3 d = abs(a - b); return max(max(d.r, d.g), d.b); }

void main() {
  vec3 c = texture2D(tDiffuse, vUv).rgb;
  vec3 cLeft = texture2D(tDiffuse, vUv - vec2(uTexelSize.x, 0.0)).rgb;
  vec3 cDown = texture2D(tDiffuse, vUv - vec2(0.0, uTexelSize.y)).rgb;
  float dLeft = colorDelta(c, cLeft);
  float dDown = colorDelta(c, cDown);
  vec2 edges = step(vec2(uEdgeThreshold), vec2(dLeft, dDown));
  if (edges.x + edges.y < 0.5) { gl_FragColor = vec4(0.0, 0.0, 0.0, 1.0); return; }
  float dRight = colorDelta(c, texture2D(tDiffuse, vUv + vec2(uTexelSize.x, 0.0)).rgb);
  float dUp = colorDelta(c, texture2D(tDiffuse, vUv + vec2(0.0, uTexelSize.y)).rgb);
  float maxD = max(max(dLeft, dDown), max(dRight, dUp));
  float dLeft2 = colorDelta(cLeft, texture2D(tDiffuse, vUv - vec2(2.0 * uTexelSize.x, 0.0)).rgb);
  float dDown2 = colorDelta(cDown, texture2D(tDiffuse, vUv - vec2(0.0, 2.0 * uTexelSize.y)).rgb);
  maxD = max(maxD, max(dLeft2, dDown2));
  vec2 finalEdges = edges * step(vec2(maxD * 0.5), vec2(dLeft, dDown));
  gl_FragColor = vec4(finalEdges.x, finalEdges.y, 0.0, 1.0);
}`,
      depthWrite: false,
      depthTest: false
    };
  }

  function createSmaaWeightShader(THREE) {
    return {
      uniforms: {
        tEdges: { value: null },
        uTexelSize: { value: new THREE.Vector2(1 / 1280, 1 / 854) }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: `uniform sampler2D tEdges;
uniform vec2 uTexelSize;
varying vec2 vUv;

vec2 computeTrapezoidWeights(float dNeg, float dPos, float cNegA, float cNegB, float cPosA, float cPosB) {
  float len = dNeg + dPos + 1.0;
  float pos = dNeg + 0.5;
  float halfLen = 0.5 * len;
  float crossNeg = cNegA - cNegB;
  float crossPos = cPosA - cPosB;
  float wA = 0.0, wB = 0.0;
  if (crossNeg * crossPos < -0.25) {
    if (pos < halfLen) {
      float w = clamp(0.5 * (1.0 - pos / halfLen), 0.0, 0.5);
      if (crossNeg > 0.0) wA = w; else wB = w;
    } else {
      float w = clamp(0.5 * (1.0 - (len - pos) / halfLen), 0.0, 0.5);
      if (crossPos > 0.0) wA = w; else wB = w;
    }
  } else if (crossNeg * crossPos > 0.25) {
    float w = clamp(0.5 * (1.0 - min(pos, len - pos) / halfLen), 0.0, 0.5);
    if (crossNeg > 0.0) wA = w; else wB = w;
  } else if (abs(crossNeg) > 0.25) {
    float w = clamp(0.5 * (1.0 - pos / len), 0.0, 0.5);
    if (crossNeg > 0.0) wA = w; else wB = w;
  } else if (abs(crossPos) > 0.25) {
    float w = clamp(0.5 * (1.0 - (len - pos) / len), 0.0, 0.5);
    if (crossPos > 0.0) wA = w; else wB = w;
  }
  return vec2(wA, wB);
}

void main() {
  vec2 e = texture2D(tEdges, vUv).rg;
  vec4 weights = vec4(0.0);
  if (e.g > 0.5) {
    float dLeft = 0.0, dRight = 0.0;
    for (int i = 1; i <= 16; i++) {
      vec2 sUv = vUv - vec2(float(i) * uTexelSize.x, 0.0);
      if (sUv.x < 0.0 || texture2D(tEdges, sUv).g < 0.5) break;
      dLeft = float(i);
    }
    for (int i = 1; i <= 16; i++) {
      vec2 sUv = vUv + vec2(float(i) * uTexelSize.x, 0.0);
      if (sUv.x > 1.0 || texture2D(tEdges, sUv).g < 0.5) break;
      dRight = float(i);
    }
    vec2 uvL = vUv - vec2(dLeft * uTexelSize.x, 0.0);
    vec2 uvR = vUv + vec2((dRight + 1.0) * uTexelSize.x, 0.0);
    weights.rg = computeTrapezoidWeights(
      dLeft, dRight,
      texture2D(tEdges, clamp(uvL, vec2(0.0), vec2(1.0))).r,
      texture2D(tEdges, clamp(uvL - vec2(0.0, uTexelSize.y), vec2(0.0), vec2(1.0))).r,
      texture2D(tEdges, clamp(uvR, vec2(0.0), vec2(1.0))).r,
      texture2D(tEdges, clamp(uvR - vec2(0.0, uTexelSize.y), vec2(0.0), vec2(1.0))).r
    );
  }
  if (e.r > 0.5) {
    float dDown = 0.0, dUp = 0.0;
    for (int i = 1; i <= 16; i++) {
      vec2 sUv = vUv - vec2(0.0, float(i) * uTexelSize.y);
      if (sUv.y < 0.0 || texture2D(tEdges, sUv).r < 0.5) break;
      dDown = float(i);
    }
    for (int i = 1; i <= 16; i++) {
      vec2 sUv = vUv + vec2(0.0, float(i) * uTexelSize.y);
      if (sUv.y > 1.0 || texture2D(tEdges, sUv).r < 0.5) break;
      dUp = float(i);
    }
    vec2 uvD = vUv - vec2(0.0, dDown * uTexelSize.y);
    vec2 uvU = vUv + vec2(0.0, (dUp + 1.0) * uTexelSize.y);
    weights.ba = computeTrapezoidWeights(
      dDown, dUp,
      texture2D(tEdges, clamp(uvD, vec2(0.0), vec2(1.0))).g,
      texture2D(tEdges, clamp(uvD - vec2(uTexelSize.x, 0.0), vec2(0.0), vec2(1.0))).g,
      texture2D(tEdges, clamp(uvU, vec2(0.0), vec2(1.0))).g,
      texture2D(tEdges, clamp(uvU - vec2(uTexelSize.x, 0.0), vec2(0.0), vec2(1.0))).g
    );
  }
  gl_FragColor = weights;
}`,
      depthWrite: false,
      depthTest: false
    };
  }

  function createSmaaBlendCasShader(THREE) {
    return {
      uniforms: {
        tDiffuse: { value: null },
        tBlend: { value: null },
        uTexelSize: { value: new THREE.Vector2(1 / 1280, 1 / 854) },
        uCasStrength: { value: 0.24 }
      },
      vertexShader: FULLSCREEN_VERTEX,
      fragmentShader: `uniform sampler2D tDiffuse;
uniform sampler2D tBlend;
uniform vec2 uTexelSize;
uniform float uCasStrength;
varying vec2 vUv;

vec3 sampleColor(vec2 uv) { return texture2D(tDiffuse, clamp(uv, vec2(0.0005), vec2(0.9995))).rgb; }

void main() {
  vec4 wHere = texture2D(tBlend, vUv);
  float wDown = wHere.r, wLeft = wHere.b;
  float wUp = texture2D(tBlend, clamp(vUv + vec2(0.0, uTexelSize.y), vec2(0.0), vec2(1.0))).g;
  float wRight = texture2D(tBlend, clamp(vUv + vec2(uTexelSize.x, 0.0), vec2(0.0), vec2(1.0))).a;
  float maxV = max(wDown, wUp), maxH = max(wLeft, wRight), maxW = max(maxV, maxH);

  vec3 color;
  if (maxW < 1e-4) {
    color = sampleColor(vUv);
  } else if (maxV >= maxH) {
    vec3 cUp = sampleColor(vUv + vec2(0.0, wUp * uTexelSize.y));
    vec3 cDn = sampleColor(vUv - vec2(0.0, wDown * uTexelSize.y));
    color = (cUp * wUp + cDn * wDown) / max(wUp + wDown, 1e-4);
  } else {
    vec3 cRt = sampleColor(vUv + vec2(wRight * uTexelSize.x, 0.0));
    vec3 cLt = sampleColor(vUv - vec2(wLeft * uTexelSize.x, 0.0));
    color = (cRt * wRight + cLt * wLeft) / max(wRight + wLeft, 1e-4);
  }

  float casWeight = uCasStrength * (1.0 - clamp(maxW * 2.6, 0.0, 1.0));
  if (casWeight > 0.005) {
    vec3 nN = sampleColor(vUv + vec2(0.0, uTexelSize.y));
    vec3 nS = sampleColor(vUv - vec2(0.0, uTexelSize.y));
    vec3 nE = sampleColor(vUv + vec2(uTexelSize.x, 0.0));
    vec3 nW = sampleColor(vUv - vec2(uTexelSize.x, 0.0));
    vec3 minRGB = min(color, min(min(nN, nS), min(nE, nW)));
    vec3 maxRGB = max(color, max(max(nN, nS), max(nE, nW)));
    vec3 amp = sqrt(clamp(min(minRGB, 1.0 - maxRGB) / max(maxRGB, vec3(1e-4)), vec3(0.0), vec3(1.0)));
    vec3 w = -amp * (casWeight * 0.25);
    color = clamp((color + (nN + nS + nE + nW) * w) / max(vec3(1.0) + 4.0 * w, vec3(0.25)), vec3(0.0), vec3(1.0));
  }
  gl_FragColor = vec4(color, 1.0);
}`,
      depthWrite: false,
      depthTest: false
    };
  }

  function attachToOpticsPipeline(opts) {
    const o = opts || {};
    const THREE = o.THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    const renderer = o.renderer;
    const scene = o.scene;
    const camera = o.camera;
    const composer = o.composer;
    const gradePass = o.gradePass;
    const msaaTarget = o.msaaTarget || (composer ? composer.renderTarget1 : null);
    const msaaSamples = typeof o.msaaSamples === "number" ? o.msaaSamples : 0;
    const depthTexture = o.depthTexture || null;

    if (!THREE || !renderer || !scene || !camera || !composer || !gradePass) return null;

    const canRunShaders = !!(
      typeof THREE.ShaderMaterial === "function" &&
      typeof THREE.WebGLRenderTarget === "function" &&
      typeof THREE.Scene === "function" &&
      typeof THREE.OrthographicCamera === "function" &&
      typeof THREE.PlaneGeometry === "function" &&
      typeof THREE.Mesh === "function"
    );

    const isGL2 = !!(renderer.capabilities && renderer.capabilities.isWebGL2);
    const maxHardwareSamples = probeMaxMsaaSamples(renderer, isGL2);
    const specularAAInstalled = installSpecularAA(THREE);
    const crispTransmissionInstalled = installCrispTransmission(THREE);
    const sharpMapBiasInstalled = installSharpMapBias(THREE);
    const texAudit = auditSceneTextures(scene, renderer, THREE);
    let shadowSnapLights = snapDirectionalShadows(scene, THREE);

    let viewW = Math.max(1, Math.round(o.width || 1280));
    let viewH = Math.max(1, Math.round(o.height || 854));
    let pr = resolvePixelRatio(o);
    let rtW = Math.max(1, Math.floor(viewW * pr));
    let rtH = Math.max(1, Math.floor(viewH * pr));
    let depthW = Math.max(1, Math.floor(rtW * 0.5));
    let depthH = Math.max(1, Math.floor(rtH * 0.5));

    const hasHalfFloat = isGL2 && !!(
      renderer.extensions &&
      (renderer.extensions.get("EXT_color_buffer_float") || renderer.extensions.get("EXT_color_buffer_half_float"))
    );
    const hdrType = hasHalfFloat ? THREE.HalfFloatType : THREE.UnsignedByteType;

    if (composer.renderTarget2 && composer.renderTarget2 !== msaaTarget) composer.renderTarget2.samples = 0;
    if (msaaTarget) msaaTarget.samples = msaaSamples;
    composer.readBuffer = msaaTarget;
    composer.writeBuffer = composer.renderTarget2;

    let auxPingTarget = null, taaTargetA = null, taaTargetB = null;
    let smaaEdgeTarget = null, smaaBlendTarget = null;
    let quadGeo = null, quadCam = null, quadScene = null, quadMesh = null;
    let taaMat = null, smaaEdgeMat = null, smaaWeightMat = null, smaaBlendMat = null;

    let taaEnabled = true, smaaEnabled = true, casStrength = 0.24;
    let frameIndex = 0, hasHistory = false, lastJitterX = 0, lastJitterY = 0;
    let savedP8 = 0, savedP9 = 0, jitterApplied = false, disposed = false;
    let camMotion = 0, resetHistoryNext = true, lastAuditFrame = -1;

    const currViewProj = typeof THREE.Matrix4 === "function" ? new THREE.Matrix4() : null;
    const currInvViewProj = typeof THREE.Matrix4 === "function" ? new THREE.Matrix4() : null;
    const prevViewProj = typeof THREE.Matrix4 === "function" ? new THREE.Matrix4() : null;

    if (canRunShaders) {
      const hdrOpts = {
        minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter,
        format: THREE.RGBAFormat, type: hdrType, depthBuffer: false, stencilBuffer: false, samples: 0
      };
      if (typeof THREE.NoColorSpace !== "undefined") hdrOpts.colorSpace = THREE.NoColorSpace;
      const ldrOpts = {
        minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter,
        format: THREE.RGBAFormat, type: THREE.UnsignedByteType, depthBuffer: false, stencilBuffer: false, samples: 0
      };

      auxPingTarget = new THREE.WebGLRenderTarget(rtW, rtH, hdrOpts);
      taaTargetA = new THREE.WebGLRenderTarget(rtW, rtH, hdrOpts);
      taaTargetB = new THREE.WebGLRenderTarget(rtW, rtH, hdrOpts);
      smaaEdgeTarget = new THREE.WebGLRenderTarget(rtW, rtH, ldrOpts);
      smaaBlendTarget = new THREE.WebGLRenderTarget(rtW, rtH, ldrOpts);

      quadGeo = new THREE.PlaneGeometry(2, 2);
      quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
      quadScene = new THREE.Scene();

      taaMat = new THREE.ShaderMaterial(createTaaResolveShader(THREE));
      taaMat.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);
      taaMat.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
      taaMat.uniforms.tDepth.value = depthTexture;
      taaMat.uniforms.uHasDepth.value = depthTexture ? 1.0 : 0.0;

      smaaEdgeMat = new THREE.ShaderMaterial(createSmaaEdgeShader(THREE));
      smaaEdgeMat.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);

      smaaWeightMat = new THREE.ShaderMaterial(createSmaaWeightShader(THREE));
      smaaWeightMat.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);

      smaaBlendMat = new THREE.ShaderMaterial(createSmaaBlendCasShader(THREE));
      smaaBlendMat.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);
      smaaBlendMat.uniforms.uCasStrength.value = casStrength;

      quadMesh = new THREE.Mesh(quadGeo, smaaBlendMat);
      quadMesh.frustumCulled = false;
      quadScene.add(quadMesh);
    }

    let taaHistoryRead = taaTargetA;
    let taaHistoryWrite = taaTargetB;

    function isPathTracerActive() {
      try {
        const pt = typeof globalThis !== "undefined" ? globalThis.__epiphanyPathTracer : null;
        if (!pt) return false;
        if (typeof pt.isEnabled === "function") return !!pt.isEnabled();
        if (typeof pt.getStatus === "function") { const st = pt.getStatus(); return !!(st && st.enabled); }
        return !!pt.enabled;
      } catch (_e) {
        return false;
      }
    }

    function computeMatrixDelta(mA, mB) {
      if (!mA || !mB || !mA.elements || !mB.elements) return 1.0;
      let maxD = 0;
      for (let i = 0; i < 16; i++) {
        const d = Math.abs(mA.elements[i] - mB.elements[i]);
        if (d > maxD) maxD = d;
      }
      return maxD;
    }

    function restoreCameraJitter() {
      if (!jitterApplied) return;
      if (camera && camera.projectionMatrix && camera.projectionMatrix.elements) {
        camera.projectionMatrix.elements[8] = savedP8;
        camera.projectionMatrix.elements[9] = savedP9;
      }
      jitterApplied = false;
    }

    function beforeSceneRender() {
      if (disposed) return;
      if (lastAuditFrame < 0 || frameIndex === 2 || frameIndex === 15 || (frameIndex - lastAuditFrame) >= 180) {
        const res = auditSceneTextures(scene, renderer, THREE);
        texAudit.maxAnisotropy = res.maxAnisotropy;
        texAudit.auditedTextures = res.auditedTextures;
        lastAuditFrame = frameIndex;
      }
      shadowSnapLights = snapDirectionalShadows(scene, THREE);

      const ptActive = isPathTracerActive();
      if (typeof camera.updateMatrixWorld === "function") camera.updateMatrixWorld();

      if (currViewProj && currInvViewProj && camera.projectionMatrix && camera.matrixWorldInverse) {
        currViewProj.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
        currInvViewProj.copy(currViewProj).invert();
        if (!hasHistory) {
          camMotion = 0;
          resetHistoryNext = true;
        } else {
          const delta = computeMatrixDelta(currViewProj, prevViewProj);
          if (delta > 0.55) { resetHistoryNext = true; camMotion = 1.0; }
          else camMotion = clamp(delta * 10.0, 0.0, 1.0);
        }
      }

      if (canRunShaders && taaEnabled && !ptActive && camera.projectionMatrix && camera.projectionMatrix.elements) {
        const sample = HALTON_8[frameIndex & 7];
        lastJitterX = sample[0];
        lastJitterY = sample[1];
        savedP8 = camera.projectionMatrix.elements[8];
        savedP9 = camera.projectionMatrix.elements[9];
        camera.projectionMatrix.elements[8] = savedP8 + (lastJitterX * 2.0) / rtW;
        camera.projectionMatrix.elements[9] = savedP9 + (lastJitterY * 2.0) / rtH;
        jitterApplied = true;
      } else {
        lastJitterX = 0;
        lastJitterY = 0;
        jitterApplied = false;
      }
    }

    function runFullscreenPass(material, target) {
      quadMesh.material = material;
      renderer.setRenderTarget(target);
      renderer.render(quadScene, quadCam);
    }

    function renderComposer(dt) {
      if (disposed) return;
      const prevTarget = renderer.getRenderTarget();
      const prevAutoClear = renderer.autoClear;
      const prevShadow = renderer.shadowMap ? renderer.shadowMap.enabled : false;
      const ptActive = isPathTracerActive();
      const runTaa = !!(canRunShaders && taaEnabled && !ptActive && taaMat && taaHistoryRead && taaHistoryWrite);
      const runSmaa = !!(canRunShaders && smaaEnabled && smaaEdgeMat && smaaWeightMat && smaaBlendMat && smaaEdgeTarget && smaaBlendTarget);

      try {
        if (!canRunShaders || !auxPingTarget) {
          composer.readBuffer = msaaTarget;
          composer.writeBuffer = composer.renderTarget2;
          composer.render(dt);
          return;
        }

        let readBuf = msaaTarget;
        let writeBuf = composer.renderTarget2;
        let msaaConsumed = false;
        const passes = composer.passes || [];

        for (let i = 0; i < passes.length; i++) {
          const pass = passes[i];
          if (!pass || pass.enabled === false) continue;

          if (pass === gradePass && runTaa) {
            if (renderer.shadowMap) renderer.shadowMap.enabled = false;
            renderer.autoClear = false;
            taaMat.uniforms.tCurrent.value = readBuf.texture;
            taaMat.uniforms.tHistory.value = taaHistoryRead.texture;
            taaMat.uniforms.tDepth.value = depthTexture;
            taaMat.uniforms.uHasDepth.value = depthTexture ? 1.0 : 0.0;
            taaMat.uniforms.uResetHistory.value = resetHistoryNext ? 1.0 : 0.0;
            taaMat.uniforms.uCamMotion.value = camMotion;
            if (currInvViewProj && prevViewProj) {
              taaMat.uniforms.uInvViewProj.value.copy(currInvViewProj);
              taaMat.uniforms.uPrevViewProj.value.copy(hasHistory ? prevViewProj : currViewProj);
            }
            runFullscreenPass(taaMat, taaHistoryWrite);
            const tmp = taaHistoryRead;
            taaHistoryRead = taaHistoryWrite;
            taaHistoryWrite = tmp;
            readBuf = taaHistoryRead;
            if (!msaaConsumed) { msaaConsumed = true; writeBuf = composer.renderTarget2; }
            hasHistory = true;
            resetHistoryNext = false;
            if (renderer.shadowMap) renderer.shadowMap.enabled = prevShadow;
            renderer.autoClear = prevAutoClear;
          }

          pass.renderToScreen = (pass === gradePass) && !runSmaa;
          pass.render(renderer, writeBuf, readBuf, dt, false);

          if (pass.needsSwap) {
            if (!msaaConsumed && readBuf === msaaTarget) {
              msaaConsumed = true;
              readBuf = writeBuf;
              writeBuf = auxPingTarget;
            } else {
              const prevRead = readBuf;
              readBuf = writeBuf;
              writeBuf = (prevRead === taaHistoryRead || prevRead === msaaTarget)
                ? (readBuf === composer.renderTarget2 ? auxPingTarget : composer.renderTarget2)
                : prevRead;
            }
          }
        }

        if (runSmaa) {
          if (renderer.shadowMap) renderer.shadowMap.enabled = false;
          renderer.autoClear = false;
          smaaEdgeMat.uniforms.tDiffuse.value = readBuf.texture;
          runFullscreenPass(smaaEdgeMat, smaaEdgeTarget);
          smaaWeightMat.uniforms.tEdges.value = smaaEdgeTarget.texture;
          runFullscreenPass(smaaWeightMat, smaaBlendTarget);
          smaaBlendMat.uniforms.tDiffuse.value = readBuf.texture;
          smaaBlendMat.uniforms.tBlend.value = smaaBlendTarget.texture;
          smaaBlendMat.uniforms.uCasStrength.value = casStrength;
          runFullscreenPass(smaaBlendMat, null);
        }

        if (prevViewProj && currViewProj) prevViewProj.copy(currViewProj);
        frameIndex++;
      } finally {
        restoreCameraJitter();
        if (renderer.shadowMap) renderer.shadowMap.enabled = prevShadow;
        renderer.autoClear = prevAutoClear;
        renderer.setRenderTarget(prevTarget);
        composer.readBuffer = msaaTarget;
        composer.writeBuffer = composer.renderTarget2;
      }
      syncDiagnostics();
    }

    function setSize(w, h, nextPr) {
      if (disposed) return;
      viewW = Math.max(1, Math.round(w));
      viewH = Math.max(1, Math.round(h));
      if (typeof nextPr === "number" && isFinite(nextPr) && nextPr > 0) pr = nextPr;
      rtW = Math.max(1, Math.floor(viewW * pr));
      rtH = Math.max(1, Math.floor(viewH * pr));
      depthW = Math.max(1, Math.floor(rtW * 0.5));
      depthH = Math.max(1, Math.floor(rtH * 0.5));

      if (auxPingTarget) auxPingTarget.setSize(rtW, rtH);
      if (taaTargetA) taaTargetA.setSize(rtW, rtH);
      if (taaTargetB) taaTargetB.setSize(rtW, rtH);
      if (smaaEdgeTarget) smaaEdgeTarget.setSize(rtW, rtH);
      if (smaaBlendTarget) smaaBlendTarget.setSize(rtW, rtH);

      if (taaMat) {
        taaMat.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);
        taaMat.uniforms.uDepthTexelSize.value.set(1 / depthW, 1 / depthH);
      }
      if (smaaEdgeMat) smaaEdgeMat.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);
      if (smaaWeightMat) smaaWeightMat.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);
      if (smaaBlendMat) smaaBlendMat.uniforms.uTexelSize.value.set(1 / rtW, 1 / rtH);

      hasHistory = false;
      resetHistoryNext = true;
    }

    function setConfig(cfg) {
      if (!cfg) return;
      if (typeof cfg.taaEnabled === "boolean") { taaEnabled = cfg.taaEnabled; resetHistoryNext = true; }
      if (typeof cfg.smaaEnabled === "boolean") smaaEnabled = cfg.smaaEnabled;
      if (typeof cfg.casStrength === "number" && isFinite(cfg.casStrength)) {
        casStrength = clamp(cfg.casStrength, 0.0, 0.6);
        if (smaaBlendMat) smaaBlendMat.uniforms.uCasStrength.value = casStrength;
      }
      if (typeof cfg.edgeThreshold === "number" && isFinite(cfg.edgeThreshold) && smaaEdgeMat) {
        smaaEdgeMat.uniforms.uEdgeThreshold.value = clamp(cfg.edgeThreshold, 0.02, 0.25);
      }
      if (typeof cfg.taaBlend === "number" && isFinite(cfg.taaBlend) && taaMat) {
        taaMat.uniforms.uBlendBase.value = clamp(cfg.taaBlend, 0.0, 0.94);
      }
      syncDiagnostics();
    }

    function resetHistory() { hasHistory = false; resetHistoryNext = true; }

    function getStatus() {
      const modeParts = [];
      if (msaaSamples > 0) modeParts.push(msaaSamples + "xMSAA");
      if (specularAAInstalled) modeParts.push("SpecAA");
      if (canRunShaders && taaEnabled) modeParts.push("TAA");
      if (canRunShaders && smaaEnabled) modeParts.push("SMAA1x");
      if (canRunShaders && smaaEnabled && casStrength > 0.005) modeParts.push("CAS");
      return {
        preset: o.preset || "default",
        msaaSamples: msaaSamples,
        maxHardwareSamples: maxHardwareSamples,
        specularAAInstalled: specularAAInstalled,
        crispTransmissionInstalled: crispTransmissionInstalled,
        sharpMapBiasInstalled: sharpMapBiasInstalled,
        postAAMode: modeParts.join("+") || "none",
        taaEnabled: !!(canRunShaders && taaEnabled),
        smaaEnabled: !!(canRunShaders && smaaEnabled),
        casStrength: Number(casStrength.toFixed(3)),
        maxAnisotropy: texAudit.maxAnisotropy,
        auditedTextures: texAudit.auditedTextures,
        shadowSnapLights: shadowSnapLights,
        pixelRatio: Number(pr.toFixed(2)),
        resolution: rtW + "x" + rtH,
        frameIndex: frameIndex,
        jitterX: Number(lastJitterX.toFixed(4)),
        jitterY: Number(lastJitterY.toFixed(4)),
        pathTracerActive: isPathTracerActive()
      };
    }

    function syncDiagnostics() {
      if (typeof globalThis !== "undefined") globalThis.__epiphanyAA = getStatus();
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      restoreCameraJitter();
      const targets = [auxPingTarget, taaTargetA, taaTargetB, smaaEdgeTarget, smaaBlendTarget];
      for (let i = 0; i < targets.length; i++) if (targets[i]) targets[i].dispose();
      const mats = [taaMat, smaaEdgeMat, smaaWeightMat, smaaBlendMat];
      for (let i = 0; i < mats.length; i++) if (mats[i]) mats[i].dispose();
      if (quadGeo) quadGeo.dispose();
      auxPingTarget = taaTargetA = taaTargetB = smaaEdgeTarget = smaaBlendTarget = null;
      taaMat = smaaEdgeMat = smaaWeightMat = smaaBlendMat = null;
      quadGeo = quadMesh = quadScene = quadCam = taaHistoryRead = taaHistoryWrite = null;
    }

    syncDiagnostics();

    return {
      msaaSamples: msaaSamples,
      maxHardwareSamples: maxHardwareSamples,
      specularAAInstalled: specularAAInstalled,
      beforeSceneRender: beforeSceneRender,
      renderComposer: renderComposer,
      setSize: setSize,
      setConfig: setConfig,
      resetHistory: resetHistory,
      getStatus: getStatus,
      syncDiagnostics: syncDiagnostics,
      dispose: dispose
    };
  }

  return {
    SPECULAR_AA_MARKER: SPECULAR_AA_MARKER,
    CRISP_TRANSMISSION_MARKER: CRISP_TRANSMISSION_MARKER,
    SHARP_MAP_MARKER: SHARP_MAP_MARKER,
    SHARP_MAP_DEFINE: SHARP_MAP_DEFINE,
    HALTON_8: HALTON_8,
    ALL_MATERIAL_TEX_KEYS: ALL_MATERIAL_TEX_KEYS,
    probeMaxMsaaSamples: probeMaxMsaaSamples,
    resolvePixelRatio: resolvePixelRatio,
    installSpecularAA: installSpecularAA,
    installCrispTransmission: installCrispTransmission,
    installSharpMapBias: installSharpMapBias,
    isReadableSurface: isReadableSurface,
    auditSceneTextures: auditSceneTextures,
    snapDirectionalShadows: snapDirectionalShadows,
    createTaaResolveShader: createTaaResolveShader,
    createSmaaEdgeShader: createSmaaEdgeShader,
    createSmaaWeightShader: createSmaaWeightShader,
    createSmaaBlendCasShader: createSmaaBlendCasShader,
    attachToOpticsPipeline: attachToOpticsPipeline
  };
});
