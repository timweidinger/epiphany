/*
 * Epiphany Human Shaders: skin, hair and eye shading for the crew and investor characters.
 *
 * Skin: pre-integrated subsurface scattering (Penner and Borshukov) driven by a 256x256 lookup
 *       texture indexed by N.L and surface curvature, thin-area back-light translucency (ears,
 *       nostrils, fingers) and a dual-lobe specular with pore-scale breakup.
 * Hair: dual-lobe Kajiya-Kay anisotropic highlights (primary plus tinted secondary), a back-lit
 *       rim, strand-level color variation, depth occlusion and a feathered alphaToCoverage edge.
 * Eye:  corneal parallax iris depth, limbal ring, radial iris fibers, sclera edge tint, an
 *       upper-eyelid shadow over the top of the eyeball and a crisp wet catchlight.
 *
 * All three are injected with onBeforeCompile into MeshStandardMaterial / MeshPhysicalMaterial,
 * so the GPU path tracer (which ignores onBeforeCompile) keeps rendering the unmodified materials.
 * pbr_textures_shaders.js calls createHumanShaderRig() once per scene rig and owns its disposal.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.EPIPHANY_HUMAN_SHADERS = api;
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  const LUT_SIZE = 256;
  // Row v of the lookup texture maps to curvature 1/r = v * v * LUT_MAX_CURVATURE (1/mm).
  const LUT_MAX_CURVATURE = 0.5;
  const CACHE_TAG = "epiphany_human_r16_";
  const DEFAULT_IRIS = Object.freeze([0.5, 0.5, 0.22]);

  // Sum-of-Gaussians skin diffusion profile (variance in mm^2, RGB weights), d'Eon and Luebke.
  const PROFILE = Object.freeze([
    [0.0064, 0.233, 0.455, 0.649],
    [0.0484, 0.100, 0.336, 0.344],
    [0.187, 0.118, 0.198, 0.0],
    [0.567, 0.113, 0.007, 0.007],
    [1.99, 0.358, 0.004, 0.0],
    [7.41, 0.078, 0.0, 0.0]
  ]);

  const lutCache = Object.create(null);

  /*
   * Integrates the diffusion profile around a ring of radius r for every N.L, as in Penner's
   * pre-integrated skin shading. Returns RGBA8 with sqrt-encoded RGB (the shader squares it).
   */
  function buildSkinLutPixels(size) {
    const n = size || LUT_SIZE;
    if (lutCache[n]) return lutCache[n];
    const px = new Uint8Array(n * n * 4);
    const S = 129;
    const D_MAX = 12.0;
    const offs = new Float32Array(S);
    const wts = new Float32Array(S * 3);
    for (let y = 0; y < n; y++) {
      const v = (y + 0.5) / n;
      const r = 1.0 / Math.max(v * v * LUT_MAX_CURVATURE, 1e-5);
      const dMax = Math.min(D_MAX, 2.0 * r * 0.999);
      let s0 = 0, s1 = 0, s2 = 0;
      for (let s = 0; s < S; s++) {
        const t = (s / (S - 1)) * 2.0 - 1.0;
        const d = dMax * t * t * t;
        const h = d / (2.0 * r);
        // dd/dt and dx/dd Jacobians: samples are dense near d = 0 where the profile is sharp.
        const jac = (3.0 * t * t + 1e-4) / Math.sqrt(1.0 - h * h);
        let pr = 0, pg = 0, pb = 0;
        for (let g = 0; g < PROFILE.length; g++) {
          const p = PROFILE[g];
          // 1D-normalized Gaussian, so each term contributes its profile weight in energy.
          const e = Math.exp(-(d * d) / (2.0 * p[0])) / Math.sqrt(p[0]);
          pr += p[1] * e; pg += p[2] * e; pb += p[3] * e;
        }
        offs[s] = 2.0 * Math.asin(h);
        wts[s * 3] = pr * jac; wts[s * 3 + 1] = pg * jac; wts[s * 3 + 2] = pb * jac;
        s0 += wts[s * 3]; s1 += wts[s * 3 + 1]; s2 += wts[s * 3 + 2];
      }
      for (let x = 0; x < n; x++) {
        const ndl = ((x + 0.5) / n) * 2.0 - 1.0;
        const th = Math.acos(ndl);
        let a0 = 0, a1 = 0, a2 = 0;
        for (let s = 0; s < S; s++) {
          const c = Math.cos(th + offs[s]);
          if (c > 0) { a0 += c * wts[s * 3]; a1 += c * wts[s * 3 + 1]; a2 += c * wts[s * 3 + 2]; }
        }
        const i = (y * n + x) * 4;
        px[i] = Math.round(255 * Math.sqrt(Math.min(1, a0 / s0)));
        px[i + 1] = Math.round(255 * Math.sqrt(Math.min(1, a1 / s1)));
        px[i + 2] = Math.round(255 * Math.sqrt(Math.min(1, a2 / s2)));
        px[i + 3] = 255;
      }
    }
    lutCache[n] = px;
    return px;
  }

  function createSkinLutTexture(THREE, size) {
    const n = size || LUT_SIZE;
    const tex = new THREE.DataTexture(buildSkinLutPixels(n), n, n, THREE.RGBAFormat);
    tex.name = "human_r16_skin_sss_lut";
    tex.wrapS = THREE.ClampToEdgeWrapping;
    tex.wrapT = THREE.ClampToEdgeWrapping;
    tex.minFilter = THREE.LinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.generateMipmaps = false;
    tex.flipY = false;
    if (typeof THREE.NoColorSpace !== "undefined") tex.colorSpace = THREE.NoColorSpace;
    tex.needsUpdate = true;
    return tex;
  }

  const RE_EYE = /(?:^|[^a-z])eyes?(?:[^a-z]|$)|eyeball|iris|sclera/i;
  const RE_EYE_EXCLUDE = /cornea|lash|eyebrow|eyelid|glass|lens|socket|shadow|tear/i;
  const RE_HAIR = /(?:^|[^a-z])hair|lashline|eyelash|eyebrow|(?:^|[^a-z])(beard|mustache|stubble)(?:[^a-z]|$)/i;
  const RE_SKIN = /(?:^|[^a-z])(skin|flesh)(?:[^a-z]|$)|mat_face_|face_skin|head_skin|neck_skin|hand_skin/i;
  const RE_SKIN_EXCLUDE = /leather|rubber|nitrile|boot|shoe|glove/i;

  // Classifies by material name only, so props and clothing can never pick up a human shader.
  function classifyHumanMaterial(mat) {
    if (!mat || (!mat.isMeshStandardMaterial && !mat.isMeshPhysicalMaterial)) return null;
    const tag = (mat.name || "").toLowerCase();
    if (!tag) return null;
    if (typeof mat.transmission === "number" && mat.transmission > 0.08) return null;
    if (RE_HAIR.test(tag)) return "hair";
    if (RE_EYE.test(tag) && !RE_EYE_EXCLUDE.test(tag)) return "eye";
    if (RE_SKIN.test(tag) && !RE_SKIN_EXCLUDE.test(tag)) return "skin";
    return null;
  }

  const RE_ARGS =
    "const in IncidentLight directLight,const in vec3 geometryPosition,const in vec3 geometryNormal,const in vec3 geometryViewDir," +
    "const in vec3 geometryClearcoatNormal,const in PhysicalMaterial material,inout ReflectedLight reflectedLight";

  const GLSL_NOISE =
    "varying vec3 vHuObj;\n" +
    "float huH1(float n){return fract(sin(n*12.9898)*43758.5453);}\n" +
    "float huN1(float x){float i=floor(x);float f=fract(x);f=f*f*(3.0-2.0*f);return mix(huH1(i),huH1(i+1.0),f);}\n" +
    "float huH3(vec3 p){p=fract(p*0.1031);p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}\n" +
    "float huN3(vec3 x){vec3 i=floor(x);vec3 f=fract(x);f=f*f*(3.0-2.0*f);" +
    "return mix(mix(mix(huH3(i),huH3(i+vec3(1,0,0)),f.x),mix(huH3(i+vec3(0,1,0)),huH3(i+vec3(1,1,0)),f.x),f.y)," +
    "mix(mix(huH3(i+vec3(0,0,1)),huH3(i+vec3(1,0,1)),f.x),mix(huH3(i+vec3(0,1,1)),huH3(i+vec3(1,1,1)),f.x),f.y),f.z);}\n";

  /*
   * Each kind lists GLSL inserted after (or, for "replace", instead of) a Three.js shader chunk.
   * Light directions, normals and view vectors are in view space, as in Three.js.
   */
  const HUMAN_SHADER_PATCHES = Object.freeze({
    skin: Object.freeze({
      globals: "uniform sampler2D uHumanSkinLut;\nvec3 huNg;float huCurv;float huThin;float huPore;float huPoreH;float huPoreFade;\n",
      after: Object.freeze({
        roughnessmap_fragment:
          // Pore-scale detail fades out once a pixel covers more than about a millimeter of skin.
          "{float huFw=length(fwidth(vHuObj));huPoreFade=1.0-smoothstep(0.0004,0.0016,huFw);" +
          "float huP=huN3(vHuObj*820.0);float huM=huN3(vHuObj*85.0);huPoreH=huP*0.65+huN3(vHuObj*2150.0)*0.35;" +
          "huPore=mix(1.0,0.30+1.40*huP,huPoreFade);" +
          "roughnessFactor=clamp(roughnessFactor+(huM-0.5)*0.08+(huP-0.5)*0.10*huPoreFade,0.24,0.92);}",
        lights_physical_pars_fragment:
          "void RE_Direct_HumanSkin(" + RE_ARGS + "){\n" +
          "vec3 huD0=reflectedLight.directDiffuse;vec3 huS0=reflectedLight.directSpecular;\n" +
          "RE_Direct_Physical(directLight,geometryPosition,geometryNormal,geometryViewDir,geometryClearcoatNormal,material,reflectedLight);\n" +
          "vec3 L=directLight.direction;float nl=dot(geometryNormal,L);float ngl=dot(huNg,L);\n" +
          // Red scatters farthest, so it follows the smooth geometric normal; green and blue keep the detail normal.
          "vec3 lut=vec3(texture2D(uHumanSkinLut,vec2(mix(nl,ngl,0.70)*0.5+0.5,huCurv)).r," +
          "texture2D(uHumanSkinLut,vec2(mix(nl,ngl,0.25)*0.5+0.5,huCurv)).gb);lut*=lut;\n" +
          "vec3 F=F_Schlick(material.specularColor,material.specularF90,saturate(dot(geometryViewDir,normalize(L+geometryViewDir))));\n" +
          "vec3 huBase=directLight.color*BRDF_Lambert(material.diffuseContribution);\n" +
          "reflectedLight.directDiffuse=huD0+huBase*lut*(1.0-F);\n" +
          // Second, sharper specular lobe for the oil film over the broad base lobe.
          "PhysicalMaterial huM2=material;huM2.roughness=clamp(material.roughness*0.62,0.14,1.0);\n" +
          "vec3 huSp2=saturate(nl)*directLight.color*BRDF_GGX(L,geometryViewDir,geometryNormal,huM2)*material.multiScatteringCompensation;\n" +
          "reflectedLight.directSpecular=huS0+(reflectedLight.directSpecular-huS0)*0.86+huSp2*0.13*huPore;\n" +
          // Light entering the back of a thin feature leaves warm and saturated toward the viewer.
          "float huTr=pow(saturate(dot(geometryViewDir,-normalize(L+huNg*0.30))),3.0)*huThin;\n" +
          "reflectedLight.directDiffuse+=huBase*vec3(1.0,0.24,0.11)*huTr*1.8;\n" +
          "}\n#undef RE_Direct\n#define RE_Direct RE_Direct_HumanSkin\n",
        normal_fragment_maps:
          "{huNg=normalize(nonPerturbedNormal);vec3 huNx=dFdx(huNg);vec3 huNy=dFdy(huNg);vec3 huPx=dFdx(vViewPosition);vec3 huPy=dFdy(vViewPosition);\n" +
          "float huK=sqrt((dot(huNx,huNx)+dot(huNy,huNy))/max(dot(huPx,huPx)+dot(huPy,huPy),1e-12))*0.001;\n" +
          "huCurv=clamp(sqrt(huK*HU_CURV_SCALE/" + LUT_MAX_CURVATURE.toFixed(2) + "),0.0,1.0);\n" +
          // vViewPosition points at the camera, so a convex surface has dN.dP < 0.
          "huThin=(dot(huNx,huPx)+dot(huNy,huPy))<0.0?smoothstep(0.04,0.18,huK):0.0;\n" +
          // Pore micro-relief as a derivative bump on the shading normal.
          "vec3 huR1=cross(huPy,normal);vec3 huR2=cross(normal,huPx);float huDet=dot(huPx,huR1);\n" +
          "vec3 huG=sign(huDet)*(dFdx(huPoreH)*huR1+dFdy(huPoreH)*huR2);\n" +
          "normal=normalize(abs(huDet)*normal+huG*HU_PORE_BUMP*huPoreFade);}",
        lights_fragment_end:
          // Multiple scattering lifts and reddens ambient light, most at grazing angles.
          "{float huNdv=saturate(dot(geometryNormal,geometryViewDir));\n" +
          "reflectedLight.indirectDiffuse+=material.diffuseContribution*vec3(1.0,0.42,0.26)*" +
          "(reflectedLight.indirectDiffuse+reflectedLight.directDiffuse*0.38)*(0.09*(1.0-huNdv)+0.035);}"
      }),
      defines: "#define HU_CURV_SCALE 8.0\n#define HU_PORE_BUMP 0.00006\n"
    }),
    hair: Object.freeze({
      globals: "varying vec3 vHuDome;\nvec3 huT;float huStrand;float huFine;float huAo;\n" +
        "float huKK(vec3 T,vec3 H,float e){float th=dot(T,H);return smoothstep(-1.0,0.0,th)*pow(max(1.0-th*th,0.0),e*0.5);}\n",
      vertGlobals: "varying vec3 vHuDome;",
      // Smooth dome normal around the head axis so separate hair cards shade as one volume.
      vertBody: "vHuDome=normalMatrix*normalize(vec3(position.x,0.055,position.z-0.04));",
      replace: Object.freeze({
        // Soft coverage with per-strand tip lengths instead of a hard alpha cutout.
        alphatest_fragment:
          "#ifdef USE_ALPHATEST\n{float huTh=mix(0.72,alphaTest,huFine);diffuseColor.a=smoothstep(huTh,huTh+0.26,diffuseColor.a);" +
          "if(diffuseColor.a<=0.004)discard;}\n#endif",
        map_fragment:
          "#ifdef USE_MAP\n{vec4 sampledDiffuseColor=texture2D(map,vMapUv);\n" +
          // Pull each card toward the texture average so root-to-tip gradients stop reading as shingles.
          "sampledDiffuseColor.rgb=mix(sampledDiffuseColor.rgb,texture2D(map,vMapUv,9.0).rgb,HU_FLATTEN);diffuseColor*=sampledDiffuseColor;}\n#endif\n" +
          // Strand textures run along UV v, so u is constant along a strand. Without a map, use the angle around the head axis.
          "{\n#ifdef USE_MAP\nfloat huX=vMapUv.x*23.0;\n#else\nfloat huX=atan(vHuObj.x,vHuObj.z-0.04)*8.75;\n#endif\n" +
          "float huFw=fwidth(huX);\n" +
          "float huS1=mix(0.5,huN1(huX*1.3+huN1(vHuObj.y*11.0)*1.4),1.0-smoothstep(0.35,1.0,huFw*1.3));\n" +
          "float huS2=mix(0.5,huN1(huX*4.6+vHuObj.y*5.0+7.3),1.0-smoothstep(0.35,1.0,huFw*4.6));\n" +
          "huFine=mix(0.5,huN1(huX*15.0+vHuObj.y*9.0+3.1),1.0-smoothstep(0.35,1.0,huFw*15.0));\n" +
          "huStrand=huS1*0.45+huS2*0.35+huFine*0.20;huFine=huFine*0.6+huS2*0.4;\n" +
          "diffuseColor.rgb*=mix(0.78,1.20,huStrand);}"
      }),
      after: Object.freeze({
        lights_physical_pars_fragment:
          "void RE_Direct_HumanHair(" + RE_ARGS + "){\n" +
          "vec3 L=directLight.direction;float nl=dot(geometryNormal,L);vec3 H=normalize(L+geometryViewDir);\n" +
          "vec3 huBase=directLight.color*BRDF_Lambert(material.diffuseContribution);\n" +
          "reflectedLight.directDiffuse+=huBase*saturate((nl+0.30)/1.30);\n" +
          "float huOcc=saturate(nl*1.4+0.45);\n" +
          "vec3 huT1=normalize(huT+geometryNormal*(-0.12+(huStrand-0.5)*0.34));\n" +
          "vec3 huT2=normalize(huT+geometryNormal*(0.14+(huStrand-0.5)*0.48));\n" +
          "vec3 huTint=clamp(material.diffuseContribution*2.4+0.03,0.0,1.0);\n" +
          // Primary cuticle highlight is narrow and takes the light color; the secondary one passes through the fiber and takes its color.
          "vec3 huLc=mix(directLight.color,vec3(dot(directLight.color,vec3(0.3333))),0.5);\n" +
          "reflectedLight.directSpecular+=huLc*huOcc*(vec3(HU_SPEC_R)*huKK(huT1,H,150.0)+huTint*HU_SPEC_TRT*huKK(huT2,H,26.0));\n" +
          // Light from behind the head scatters forward through the outer strands.
          "float huRim=pow(saturate(dot(geometryViewDir,-L)*0.5+0.5),5.0)*pow(1.0-saturate(abs(dot(geometryNormal,geometryViewDir))),2.0);\n" +
          "reflectedLight.directDiffuse+=directLight.color*huTint*huRim*HU_RIM;\n" +
          "}\n#undef RE_Direct\n#define RE_Direct RE_Direct_HumanHair\n",
        normal_fragment_maps:
          "{vec3 huNg=normalize(nonPerturbedNormal);vec3 huUp=normalize((viewMatrix*vec4(0.06,1.0,0.04,0.0)).xyz);\n" +
          "huT=huUp;\n#ifdef USE_MAP\n{vec3 huQ0=dFdx(-vViewPosition);vec3 huQ1=dFdy(-vViewPosition);vec2 huSt0=dFdx(vMapUv);vec2 huSt1=dFdy(vMapUv);\n" +
          "vec3 huBt=cross(huQ1,huNg)*huSt0.y+cross(huNg,huQ0)*huSt1.y;if(dot(huBt,huBt)>1e-18)huT=normalize(huBt);}\n#endif\n" +
          "normal=normalize(mix(normal,normalize(vHuDome),HU_DOME));\n" +
          "huT=normalize(huT-normal*dot(normal,huT)+huT*0.02);\n" +
          "float huNdv=abs(dot(huNg,normalize(vViewPosition)));\n" +
          // Top layers are lit, under layers and the gaps between clumps are occluded.
          "vec3 huNw=inverseTransformDirection(normal,viewMatrix);\n" +
          "huAo=mix(0.50,1.0,smoothstep(-0.55,0.55,huNw.y))*mix(0.58,1.0,smoothstep(0.18,0.55,huStrand));\n" +
          "diffuseColor.a*=smoothstep(0.05,HU_FEATHER,huNdv+(huFine-0.5)*0.42);}",
        lights_fragment_end:
          "{reflectedLight.directDiffuse*=huAo;reflectedLight.indirectDiffuse*=huAo;reflectedLight.directSpecular*=huAo;" +
          "reflectedLight.indirectSpecular*=huAo*0.30;}"
      }),
      defines: "#define HU_SPEC_R 0.022\n#define HU_SPEC_TRT 0.036\n#define HU_RIM 0.14\n#define HU_FEATHER 0.30\n#define HU_DOME 0.70\n#define HU_FLATTEN 0.50\n"
    }),
    eye: Object.freeze({
      globals: "uniform vec3 uHumanIris;\nvec3 huNg;vec3 huRadV=vec3(0.0);float huIris=0.0;float huRad=0.0;float huCatch=0.0;\n",
      replace: Object.freeze({
        map_fragment:
          "#ifdef USE_MAP\n{\n" +
          "vec2 huC=vMapUv-uHumanIris.xy;huRad=length(huC)/uHumanIris.z;huIris=1.0-smoothstep(0.80,1.02,huRad);\n" +
          // Tangent frame from screen-space derivatives, as Three.js does for normal maps without tangents.
          "vec3 huN=normalize(vNormal);vec3 huQ0=dFdx(-vViewPosition);vec3 huQ1=dFdy(-vViewPosition);vec2 huSt0=dFdx(vMapUv);vec2 huSt1=dFdy(vMapUv);\n" +
          "vec3 huQ1p=cross(huQ1,huN);vec3 huQ0p=cross(huN,huQ0);vec3 huTt=huQ1p*huSt0.x+huQ0p*huSt1.x;vec3 huBt=huQ1p*huSt0.y+huQ0p*huSt1.y;\n" +
          "float huDet=max(dot(huTt,huTt),dot(huBt,huBt));float huSc=huDet==0.0?0.0:inversesqrt(huDet);\n" +
          "vec3 huV=normalize(vViewPosition);huRadV=(huTt*huC.x+huBt*huC.y)*huSc/uHumanIris.z;\n" +
          // The iris sits behind the cornea: slide it against the view direction, pinned at the limbus.
          "vec2 huPar=vec2(dot(huV,huTt),dot(huV,huBt))*huSc/max(dot(huV,huN),0.40);\n" +
          // Catchlight: a soft-box reflection held up and to the side of the pupil in screen terms, drifting with the view.
          "vec3 huUpV=normalize((viewMatrix*vec4(0.0,1.0,0.0,0.0)).xyz);vec3 huRtV=normalize(cross(huUpV,huV));\n" +
          "vec2 huUpUv=vec2(dot(huUpV,huTt),dot(huUpV,huBt))*huSc;vec2 huRtUv=vec2(dot(huRtV,huTt),dot(huRtV,huBt))*huSc;\n" +
          "vec2 huQ=huC/uHumanIris.z-huPar*0.45;vec2 huQ1c=vec2(dot(huQ,huRtUv),dot(huQ,huUpUv))-vec2(-0.30,0.14);vec2 huQ2c=vec2(dot(huQ,huRtUv),dot(huQ,huUpUv))-vec2(0.26,-0.30);\n" +
          "huCatch=(1.0-smoothstep(0.020,0.075,length(max(abs(huQ1c)-vec2(0.038,0.024),0.0))))+0.14*(1.0-smoothstep(0.03,0.07,length(huQ2c)));\n" +
          "vec2 huUv=vMapUv-huPar*uHumanIris.z*HU_IRIS_DEPTH*huIris*(1.0-huRad*huRad*0.55);\n" +
          "vec4 sampledDiffuseColor=texture2D(map,huUv);\n" +
          "vec2 huC2=huUv-uHumanIris.xy;float huR2=length(huC2)/uHumanIris.z;float huAng=atan(huC2.y,huC2.x);\n" +
          "float huFib=huN1(huAng*38.0+huN1(huR2*7.0)*2.0)*0.6+huN1(huAng*96.0+huR2*5.0)*0.4;\n" +
          "float huFibMask=smoothstep(0.34,0.50,huR2)*(1.0-smoothstep(0.80,0.95,huR2));\n" +
          "sampledDiffuseColor.rgb*=1.0+(huFib-0.5)*0.42*huFibMask;\n" +
          "sampledDiffuseColor.rgb*=1.0-0.28*exp(-pow((huR2-0.93)/0.10,2.0));\n" +
          // Sclera reddens and darkens toward the corners where the conjunctiva shows.
          "sampledDiffuseColor.rgb*=mix(vec3(1.0),vec3(0.92,0.76,0.72),smoothstep(1.35,2.60,huR2));\n" +
          "diffuseColor*=sampledDiffuseColor;\n" +
          "}\n#endif"
      }),
      after: Object.freeze({
        // The iris stroma is matte; the wet look belongs to the tear film (clearcoat) above it.
        roughnessmap_fragment: "roughnessFactor=mix(roughnessFactor,max(roughnessFactor,HU_IRIS_ROUGHNESS),huIris);",
        // The iris mesh is a recessed dish; reflections come off a virtual convex cornea above it.
        normal_fragment_maps: "huNg=normalize(nonPerturbedNormal+huRadV*HU_CORNEA_BULGE*(1.0-smoothstep(0.50,1.02,huRad)));",
        clearcoat_normal_fragment_maps: "#ifdef USE_CLEARCOAT\nclearcoatNormal=huNg;\n#endif",
        // A mirror-sharp tear film turns the room into speckle at this size; soften it and let the catchlight read.
        lights_physical_fragment: "#ifdef USE_CLEARCOAT\nmaterial.clearcoatRoughness=max(material.clearcoatRoughness,HU_TEAR_ROUGHNESS);\n#endif",
        lights_fragment_end:
          "{vec3 huNw=inverseTransformDirection(huNg,viewMatrix);\n" +
          // The upper lid and lashes shade roughly the top fifth of the exposed eyeball.
          "float huLid=1.0-HU_LID_SHADOW*smoothstep(0.10,0.50,huNw.y);\n" +
          // Radiance of a white card under the scene's ambient light, so the catchlight tracks exposure.
          "float huAmb=dot(irradiance+iblIrradiance,vec3(0.3333))*RECIPROCAL_PI;\n" +
          "reflectedLight.directDiffuse*=huLid;reflectedLight.indirectDiffuse*=huLid;reflectedLight.directSpecular*=huLid;reflectedLight.indirectSpecular*=huLid;\n" +
          // Keep the room reflection in the tear film below the level where it hazes over the iris.
          "#ifdef USE_CLEARCOAT\nclearcoatSpecularIndirect*=huLid*HU_TEAR_REFLECTION;clearcoatSpecularDirect*=huLid;\n#endif\n" +
          "reflectedLight.indirectSpecular+=vec3(1.0,0.98,0.95)*min(huAmb*HU_CATCHLIGHT,1.4)*huCatch*huLid;}"
      }),
      defines: "#define HU_IRIS_DEPTH 0.30\n#define HU_CORNEA_BULGE 0.8\n#define HU_IRIS_ROUGHNESS 0.70\n#define HU_TEAR_ROUGHNESS 0.10\n#define HU_TEAR_REFLECTION 0.22\n#define HU_LID_SHADOW 0.62\n#define HU_CATCHLIGHT 3.0\n"
    })
  });

  function patchHumanShader(shader, kind, uniforms) {
    const spec = HUMAN_SHADER_PATCHES[kind];
    if (!spec || !shader || typeof shader.vertexShader !== "string" || typeof shader.fragmentShader !== "string") return false;
    let frag = shader.fragmentShader;
    let vert = shader.vertexShader;
    if (frag.indexOf("vHuObj") !== -1) return false;
    if (vert.indexOf("#include <common>") === -1 || vert.indexOf("#include <begin_vertex>") === -1) return false;
    if (frag.indexOf("#include <common>") === -1 || frag.indexOf("#include <lights_physical_pars_fragment>") === -1) return false;

    shader.vertexShader = vert
      .replace("#include <common>", "#include <common>\nvarying vec3 vHuObj;" + (spec.vertGlobals || ""))
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvHuObj=position;" + (spec.vertBody || ""));

    frag = frag.replace("#include <common>", "#include <common>\n" + spec.defines + GLSL_NOISE + spec.globals);
    const rep = spec.replace || {};
    for (const chunk in rep) frag = frag.replace("#include <" + chunk + ">", rep[chunk]);
    for (const chunk in spec.after) {
      const inc = "#include <" + chunk + ">";
      frag = frag.replace(inc, inc + "\n" + spec.after[chunk]);
    }
    shader.fragmentShader = frag;
    if (uniforms && shader.uniforms) {
      for (const k in uniforms) shader.uniforms[k] = uniforms[k];
    }
    return true;
  }

  // Installed materials and their uniform holders. A WeakMap, not material.userData, because
  // userData is copied to clones that do not carry onBeforeCompile.
  const uniformStore = new WeakMap();

  function getHumanUniforms(mat) {
    return (mat && uniformStore.get(mat)) || null;
  }

  function installHumanShader(mat, kind) {
    if (!mat || !HUMAN_SHADER_PATCHES[kind]) return false;
    if (uniformStore.has(mat)) return false;
    if (!mat.userData) mat.userData = {};

    const uniforms = {};
    if (kind === "skin") uniforms.uHumanSkinLut = { value: null };
    if (kind === "eye") {
      const cfg = mat.userData.humanEye || {};
      uniforms.uHumanIris = {
        value: [
          typeof cfg.irisU === "number" ? cfg.irisU : DEFAULT_IRIS[0],
          typeof cfg.irisV === "number" ? cfg.irisV : DEFAULT_IRIS[1],
          typeof cfg.irisRadius === "number" ? cfg.irisRadius : DEFAULT_IRIS[2]
        ]
      };
    }
    uniformStore.set(mat, uniforms);

    const prevOnBeforeCompile = typeof mat.onBeforeCompile === "function" ? mat.onBeforeCompile : null;
    const prevKeyFn = typeof mat.customProgramCacheKey === "function" ? mat.customProgramCacheKey : null;
    const cacheTag = CACHE_TAG + kind;

    mat.userData.__epiphanyHumanKind = kind;
    mat.customProgramCacheKey = function () {
      let base = "";
      if (prevKeyFn) {
        try { base = String(prevKeyFn.call(this) || ""); } catch (_e) { base = ""; }
      }
      return base ? base + "|" + cacheTag : cacheTag;
    };
    mat.onBeforeCompile = function (shader, renderer) {
      if (prevOnBeforeCompile) prevOnBeforeCompile.call(this, shader, renderer);
      patchHumanShader(shader, kind, uniforms);
    };

    // Opaque hair (shell caps, lash strips) gets a coverage-feathered silhouette under MSAA.
    if (kind === "hair" && mat.transparent !== true && mat.alphaToCoverage !== true) mat.alphaToCoverage = true;
    mat.needsUpdate = true;
    return true;
  }

  /*
   * One rig per scene. apply() is safe to call again for a material another rig already patched
   * (characters share GLB materials across scenes): it only rebinds this rig's lookup texture.
   */
  function createHumanShaderRig(opts) {
    const o = opts || {};
    const THREE = o.THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    if (!THREE || typeof THREE.DataTexture !== "function") return null;

    let lut = null;
    let disposed = false;
    const bound = [];
    const stats = { skin: 0, hair: 0, eye: 0 };

    function apply(mat, kind) {
      if (disposed || !mat) return false;
      const k = kind || classifyHumanMaterial(mat);
      if (!k) return false;
      const fresh = installHumanShader(mat, k);
      const u = getHumanUniforms(mat);
      if (!u) return false;
      if (k === "skin") {
        if (u.uHumanSkinLut) {
          if (!lut) lut = createSkinLutTexture(THREE, o.lutSize);
          u.uHumanSkinLut.value = lut;
          bound.push(u.uHumanSkinLut);
        }
      }
      stats[k] += 1;
      return fresh;
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      for (let i = 0; i < bound.length; i++) {
        if (bound[i].value === lut) bound[i].value = null;
      }
      bound.length = 0;
      if (lut) lut.dispose();
      lut = null;
    }

    return {
      classify: classifyHumanMaterial,
      apply: apply,
      getLutTexture: function () { return lut; },
      getStatus: function () { return { skin: stats.skin, hair: stats.hair, eye: stats.eye, lutBuilt: !!lut, disposed: disposed }; },
      dispose: dispose
    };
  }

  return {
    LUT_SIZE: LUT_SIZE,
    LUT_MAX_CURVATURE: LUT_MAX_CURVATURE,
    HUMAN_SHADER_PATCHES: HUMAN_SHADER_PATCHES,
    buildSkinLutPixels: buildSkinLutPixels,
    createSkinLutTexture: createSkinLutTexture,
    classifyHumanMaterial: classifyHumanMaterial,
    patchHumanShader: patchHumanShader,
    installHumanShader: installHumanShader,
    getHumanUniforms: getHumanUniforms,
    createHumanShaderRig: createHumanShaderRig
  };
});
