/*
 * Epiphany Human Shaders: skin, hair and eye shading for the crew and investor characters.
 *
 * Skin: pre-integrated subsurface scattering (Penner and Borshukov) driven by a 256x256 lookup
 *       texture indexed by N.L and surface curvature, thin-area back-light translucency (ears,
 *       nostrils, fingers) and a dual-lobe specular with pore-scale breakup.
 * Hair: dual-lobe Kajiya-Kay anisotropic highlights along the strand direction (primary plus
 *       tinted secondary), a back-lit rim, per-strand highlight shifts, root darkening and soft
 *       alphaToCoverage edges. Covers head hair, brows, lashes and beards. Cards textured with the
 *       shared groom atlas (texture name contains "hair_atlas": data texture R = strand ID, vertex
 *       normals bent toward the scalp) get "groom" mode; any other hair card gets the generic mode.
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
  const RE_CREW_CLOTH = /mat_(pants_mechanic|hoodie_navy|cargo_dark|jacket_olive|shirt_dickies|shirt_shop|canvas_duck|suit_charcoal|suit_slate|suit_navy|boot_black|boot_brown|dress_shoe)/i;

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
      globals: "uniform sampler2D uHumanSkinLut;uniform float uHumanDetail;\nvec3 huNg;float huCurv;float huThin;float huCreaseSpec=1.0;float huEarMatte=0.0;float huPore;float huPoreH;float huPoreFade;float huCav=1.0;\n" +
        "#ifdef HU_SKIN_CT\nuniform sampler2D uHumanSkinCT;\n#endif\n" +
        // Nearest and second-nearest cell distances: plateaus split by furrows, like skin micro-relief.
        "vec2 huCell(vec3 x){vec3 p=floor(x);vec3 f=fract(x);float d1=8.0;float d2=8.0;\n" +
        "for(int k=-1;k<=1;k++)for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){vec3 g=vec3(float(i),float(j),float(k));\n" +
        "vec3 r=g+vec3(huH3(p+g),huH3(p+g+17.3),huH3(p+g+41.7))-f;float d=dot(r,r);if(d<d1){d2=d1;d1=d;}else if(d<d2){d2=d;}}\n" +
        "return sqrt(vec2(d1,d2));}\n",
      after: Object.freeze({
        map_fragment:
          // Uneven blood and pigment under the surface: faint warm blotches a few millimeters to a centimeter wide.
          "{float huB=huN3(vHuObj*42.0)*0.6+huN3(vHuObj*120.0)*0.4;" +
          "diffuseColor.rgb*=mix(vec3(1.0),vec3(1.035,0.945,0.93),smoothstep(0.42,0.80,huB)*HU_BLOTCH);}",
        roughnessmap_fragment:
          // Micro-relief fades out once a pixel covers more than about a millimeter of skin.
          "{float huFw=length(fwidth(vHuObj));huPoreFade=1.0-smoothstep(0.0003,0.0011,huFw);float huM=huN3(vHuObj*85.0);huPoreH=0.5;\n" +
          "if(huPoreFade>0.0&&uHumanDetail>0.5){vec2 huC=huCell(vHuObj*1300.0);\n" +
          "huPoreH=smoothstep(0.0,0.24,huC.y-huC.x)*0.70-smoothstep(0.16,0.0,huC.x)*0.30+huN3(vHuObj*3100.0)*0.30;}\n" +
          "huPore=mix(1.0,0.40+0.85*huPoreH,huPoreFade);diffuseColor.rgb*=1.0-(0.62-huPoreH)*0.05*huPoreFade;" +
          "huEarMatte=smoothstep(0.945,0.975,roughnessFactor);" +
          "roughnessFactor=mix(clamp(roughnessFactor+(huM-0.5)*0.08+(0.5-huPoreH)*0.12*huPoreFade,0.58,0.95),max(roughnessFactor,0.97),huEarMatte);}",
        lights_physical_pars_fragment:
          "void RE_Direct_HumanSkin(" + RE_ARGS + "){\n" +
          "vec3 huD0=reflectedLight.directDiffuse;vec3 huS0=reflectedLight.directSpecular;\n" +
          "RE_Direct_Physical(directLight,geometryPosition,geometryNormal,geometryViewDir,geometryClearcoatNormal,material,reflectedLight);\n" +
          "vec3 L=directLight.direction;float nl=dot(geometryNormal,L);float ngl=dot(huNg,L);\n" +
          // Red scatters farthest, so it follows the smooth geometric normal; green and blue keep the detail normal.
          "vec3 lut=vec3(texture2D(uHumanSkinLut,vec2(mix(nl,ngl,0.70)*0.5+0.5,huCurv)).r," +
          "texture2D(uHumanSkinLut,vec2(mix(nl,ngl,0.25)*0.5+0.5,huCurv)).gb);lut*=lut;\n" +
          // Shadow maps do not self-shadow the far side of the head, so end the wrap a little past the smooth terminator.
          "lut*=smoothstep(-0.42,-0.04,ngl);\n" +
          "float huAlum=dot(material.diffuseContribution,vec3(0.2126,0.7152,0.0722));\n" +
          "float huLightWarm=saturate((directLight.color.r-directLight.color.b)/max(directLight.color.r,1e-4));\n" +
          "float huEarZone=max(huEarMatte,huThin);\n" +
          "float huMel=1.0-smoothstep(0.14,0.28,huAlum);\n" +
          "lut=mix(lut,vec3(lut.g*1.04,lut.g,lut.b*1.12),saturate(huEarZone*huLightWarm*0.85+huMel*0.72));\n" +
          "vec3 F=F_Schlick(material.specularColor,material.specularF90,saturate(dot(geometryViewDir,normalize(L+geometryViewDir))));\n" +
          "vec3 huBase=directLight.color*BRDF_Lambert(material.diffuseContribution);\n" +
          "reflectedLight.directDiffuse=huD0+huBase*lut*(1.0-F);\n" +
          // Second, restrained satin specular lobe with a soft roll-off so overhead fluorescents never blow out foreheads or forearms.
          "float huSpecS=mix(0.16,1.0,smoothstep(0.025,0.16,huAlum))*mix(0.32,1.0,smoothstep(0.012,0.065,huAlum))*(1.0-0.55*huMel);\n" +
          "float huEarRim=1.0-0.82*huEarMatte*pow(1.0-saturate(dot(geometryNormal,geometryViewDir)),1.4);\n" +
          "float huPinnaSpec=(1.0-0.55*huThin)*(1.0-0.48*huThin)*huCreaseSpec*(1.0-0.88*huEarMatte)*huEarRim;\n" +
          "PhysicalMaterial huM2=material;huM2.roughness=clamp(material.roughness*0.88,0.48,1.0);\n" +
          "vec3 huSp2=saturate(nl)*directLight.color*BRDF_GGX(L,geometryViewDir,geometryNormal,huM2)*material.multiScatteringCompensation;\n" +
          "vec3 huSd=((reflectedLight.directSpecular-huS0)*0.48+huSp2*0.026*huPore)*huSpecS*huPinnaSpec;\n" +
          "reflectedLight.directSpecular=huS0+huSd/(1.0+huSd*1.35);\n" +
          // Light entering the back of a thin feature leaves warm and subtle toward the viewer (clamped so back-lit/sodium earlobes never glow crimson or peach).
          "float huTr=pow(saturate(dot(geometryViewDir,-normalize(L+huNg*0.30))),3.0)*huThin*(1.0-0.75*huEarMatte)*(1.0-0.88*huLightWarm);\n" +
          "vec3 huTrTint=mix(vec3(1.0,0.24,0.11),vec3(0.95,0.58,0.36),huLightWarm);\n" +
          "reflectedLight.directDiffuse+=huBase*huTrTint*huTr*0.35;\n" +
          // Strictly under warm amber sodium lamps (never neutral/cool indoor lights), clamp neon-crimson red overshoot on ear pinna/lobes while preserving natural warm skin tone.
          "float huSodiumEar=huEarZone*smoothstep(0.35,0.75,huLightWarm);\n" +
          "if(huSodiumEar>0.01){vec3 huEarAdd=reflectedLight.directDiffuse-huD0;" +
          "float huEarRedEx=max(huEarAdd.r-huEarAdd.g*2.55,0.0);" +
          "reflectedLight.directDiffuse.r-=huEarRedEx*huSodiumEar*0.85;}\n" +
          "}\n#undef RE_Direct\n#define RE_Direct RE_Direct_HumanSkin\n",
        normal_fragment_maps:
          "{huNg=normalize(nonPerturbedNormal);vec3 huNx=dFdx(huNg);vec3 huNy=dFdy(huNg);vec3 huPx=dFdx(vViewPosition);vec3 huPy=dFdy(vViewPosition);\n" +
          "float huK=sqrt((dot(huNx,huNx)+dot(huNy,huNy))/max(dot(huPx,huPx)+dot(huPy,huPy),1e-12))*0.001;\n" +
          "huCurv=clamp(sqrt(huK*HU_CURV_SCALE/" + LUT_MAX_CURVATURE.toFixed(2) + "),0.0,HU_CURV_MAX);\n" +
          // vViewPosition points at the camera, so a convex surface has dN.dP < 0; catch full ear pinna & lobes (huK >= 0.065) plus concave ear folds.
          "huThin=(dot(huNx,huPx)+dot(huNy,huPy))<0.0?smoothstep(0.065,0.22,huK):0.0;\n" +
          "huCreaseSpec=1.0-0.72*smoothstep(0.055,0.18,huK);\n" +
          // Pore micro-relief as a derivative bump on the shading normal.
          "vec3 huR1=cross(huPy,normal);vec3 huR2=cross(normal,huPx);float huDet=dot(huPx,huR1);\n" +
          "vec3 huG=sign(huDet)*(dFdx(huPoreH)*huR1+dFdy(huPoreH)*huR2);\n" +
          "normal=normalize(abs(huDet)*normal+huG*HU_PORE_BUMP*huPoreFade);}\n" +
          // Baked maps, when the asset has them, replace the screen-space estimates: R is the LUT's curvature
          // axis for the true curvature (scaled like the estimate), G thickness (1 = 0 mm, 0 = 20 mm), B cavity.
          "#if defined(HU_SKIN_CT)&&defined(USE_MAP)\n{vec3 huCT=texture2D(uHumanSkinCT,vMapUv).rgb;" +
          "huCurv=clamp(huCT.r*HU_CT_CURV,0.0,HU_CURV_MAX);huThin=smoothstep(0.08,0.45,huCT.g);huCav=huCT.b;}\n#endif",
        lights_fragment_maps:
          // Ambient light scatters too: red, which travels farthest under the skin, takes the smooth normal's irradiance.
          "#if defined(USE_ENVMAP)&&defined(STANDARD)&&defined(ENVMAP_TYPE_CUBE_UV)\n" +
          "iblIrradiance.r+=(getIBLIrradiance(huNg).r-getIBLIrradiance(geometryNormal).r)*0.70;\n#endif",
        lights_fragment_end:
          // Multiple scattering lifts and reddens ambient light, softening flat fluorescent skin and dark orbital crevices.
          "{float huNdv=saturate(dot(geometryNormal,geometryViewDir));\n" +
          "float huAlumRaw=dot(material.diffuseContribution,vec3(0.2126,0.7152,0.0722));\n" +
          "float huNwUp=saturate(inverseTransformDirection(huNg,viewMatrix).y);\n" +
          "float huDarkLift=mix(0.38,1.0,smoothstep(0.012,0.065,huAlumRaw));\n" +
          "float huAlumE=max(huAlumRaw,0.008);\n" +
          "float huAmbLum=dot((irradiance+iblIrradiance)*RECIPROCAL_PI,vec3(0.2126,0.7152,0.0722));\n" +
          "float huDirLum=dot(reflectedLight.directDiffuse,vec3(0.2126,0.7152,0.0722))/huAlumE;\n" +
          "float huSceneLum=huAmbLum+huDirLum*0.42;\n" +
          "float huDim=1.0-smoothstep(0.08,0.34,huSceneLum);\n" +
          "float huDarkDeep=(1.0-smoothstep(0.012,0.055,huAlumRaw))*(1.0-huDim);\n" +
          "float huDarkUp=huDarkDeep*smoothstep(0.18,0.82,huNwUp);\n" +
          "reflectedLight.indirectDiffuse+=material.diffuseContribution*vec3(1.0,0.46,0.30)*" +
          "(reflectedLight.indirectDiffuse+reflectedLight.directDiffuse*0.44)*(0.135*(1.0-huNdv)+0.068)*huDarkLift*(1.0-0.80*huDarkUp);\n" +
          // Low-light pre-dawn readability: divide by true albedo luminance (>= 0.008) BEFORE any dark-skin clamp so bright indoor rooms NEVER trigger pre-dawn rim on dark skin.
          "float huDawnRim=pow(1.0-huNdv,2.0);\n" +
          "vec3 huDawnTint=mix(vec3(0.44,0.295,0.170),max((irradiance+iblIrradiance)*RECIPROCAL_PI,vec3(0.16,0.115,0.078)),0.36);\n" +
          "reflectedLight.indirectDiffuse+=huDim*(max(material.diffuseContribution,vec3(0.090,0.058,0.038))*huDawnTint*(0.82+1.30*huDawnRim)+vec3(0.098,0.068,0.040)*huDawnRim);\n" +
          // Temper bright overhead fluorescent glare on upward-facing dark-melanin volar forearms (both direct & overhead indirect + soft shoulder) without affecting dark-scene detection.
          "float huDarkUpClamp=1.0-0.62*huDarkUp;\n" +
          "float huDarkDirL=dot(reflectedLight.directDiffuse,vec3(0.2126,0.7152,0.0722));\n" +
          "reflectedLight.directDiffuse*=huDarkUpClamp/(1.0+22.0*huDarkDeep*huDarkDirL);\n" +
          "reflectedLight.indirectDiffuse*=(1.0-0.50*huDarkUp);\n" +
          // Lock upturned deep-melanin volar forearms (linear albedo ~0.09..0.18 vs lighter cast >=0.36) to upper-arm tone under overhead indoor fluorescents.
          "float huDarkSkin=(1.0-smoothstep(0.14,0.28,huAlumRaw))*(1.0-huDim);\n" +
          "float huDarkUp2=max(huDarkDeep,huDarkSkin)*smoothstep(0.02,0.52,huNwUp);\n" +
          "reflectedLight.directDiffuse*=(1.0-0.54*huDarkUp2)/(1.0+1.18*huDarkSkin*max(huDirLum-0.22,0.0)*(0.25+0.75*smoothstep(0.02,0.52,huNwUp)));\n" +
          "reflectedLight.indirectDiffuse*=(1.0-0.44*huDarkUp2);\n" +
          // Creases, pores, and matte earlobes hide both specular lobes and the room reflection; temper env sheen on dark skin so fluorescents never turn forearms pale.
          "float huSpecE=mix(0.14,1.0,smoothstep(0.025,0.16,huAlumRaw))*huDarkLift*(1.0-0.42*huDarkSkin)*(1.0-0.55*huDarkUp)*(1.0-0.70*huDarkUp2);\n" +
          "vec3 huSpecTint=mix(vec3(1.06,0.88,0.74),vec3(1.0),smoothstep(0.08,0.26,huAlumRaw));\n" +
          "float huCs=mix(HU_CAV_SPEC,1.0,huCav);reflectedLight.directSpecular*=huCs*huSpecTint*(1.0-0.72*huDarkUp2);" +
          "vec3 huIs=reflectedLight.indirectSpecular*huCs*0.24*huSpecE*huSpecTint*(1.0-0.55*huThin)*(1.0-0.48*huThin)*huCreaseSpec*(1.0-0.90*huEarMatte);reflectedLight.indirectSpecular=huIs/(1.0+huIs*0.90);}"
      }),
      defines: "#define HU_CURV_SCALE 5.0\n#define HU_CURV_MAX 0.62\n#define HU_PORE_BUMP 0.00006\n#define HU_BLOTCH 1.0\n#define HU_CT_CURV 2.236\n#define HU_CAV_SPEC 0.20\n"
    }),
    hair: Object.freeze({
      globals: "varying vec3 vHuDome;\n" +
        "uniform float uHumanStrandAxis;\nvec3 huT;float huStrand=0.5;float huRoot=1.0;float huAo=1.0;float huSpecMask=1.0;\n" +
        "float huKK(vec3 T,vec3 H,float e){float th=dot(T,H);return smoothstep(-1.0,0.0,th)*pow(max(1.0-th*th,0.0),e*0.5);}\n",
      vertGlobals: "varying vec3 vHuDome;\n",
      // Smooth dome normal around the head axis so separate hair cards shade as one volume (generic mode).
      vertBody: "vHuDome=normalMatrix*normalize(vec3(position.x,0.055,position.z-0.04));\n",
      replace: Object.freeze({
        // The baked strand alpha goes to alpha-to-coverage as is. Sharpening or thresholding it erases
        // brows, stubble and wisps once mipmaps average the coverage.
        alphatest_fragment: "#ifdef USE_ALPHATEST\nif(diffuseColor.a<alphaTest*0.5)discard;\n#endif",
        map_fragment:
          "#ifdef USE_MAP\n{vec4 sampledDiffuseColor=texture2D(map,vMapUv);\n#ifndef HU_GROOM\n" +
          // Generic cards carry no strand ID, so take it from the texture: strands brighter than their blurred surroundings.
          "float huL=dot(sampledDiffuseColor.rgb,vec3(0.3333));float huLl=dot(texture2D(map,vMapUv,3.0).rgb,vec3(0.3333));\n" +
          "huStrand=clamp(0.5+(huL-huLl)/max(huLl,0.04)*0.9,0.0,1.0);\n" +
          "#endif\n" +
          "diffuseColor*=sampledDiffuseColor;}\n#endif\n" +
          "#ifdef HU_GROOM\n{float huSid=0.5;float huRgh=0.80;\n#ifdef USE_ROUGHNESSMAP\nvec3 huData=texture2D(roughnessMap,vRoughnessMapUv).rgb;huSid=huData.r;huRgh=huData.g;\n#endif\n" +
          "huStrand=huSid;huSpecMask=1.0-smoothstep(0.84,0.96,huRgh);" +
          "huRoot=mix(0.84,1.0,smoothstep(0.0,0.32,1.0-fract(vMapUv.y*2.0)));}\n#endif"
      }),
      after: Object.freeze({
        lights_physical_pars_fragment:
          "void RE_Direct_HumanHair(" + RE_ARGS + "){\n" +
          "vec3 L=directLight.direction;float nl=dot(geometryNormal,L);vec3 H=normalize(L+geometryViewDir);\n" +
          "vec3 huBase=directLight.color*BRDF_Lambert(material.diffuseContribution);\n" +
          "reflectedLight.directDiffuse+=huBase*saturate((nl+0.30)/1.30);\n" +
          "float huOcc=saturate(nl*1.4+0.45);\n" +
          // Two highlights shifted in opposite directions along the strand, each shifted again per strand.
          "vec3 huT1=normalize(huT+geometryNormal*(-0.10+(huStrand-0.5)*0.30));\n" +
          "vec3 huT2=normalize(huT+geometryNormal*(0.14+(huStrand-0.5)*0.44));\n" +
          "vec3 huTint=clamp(material.diffuseContribution*2.2+0.025,0.0,1.0);\n" +
          "float huAlum=dot(material.diffuseContribution,vec3(0.2126,0.7152,0.0722));\n" +
          "float huDry=mix(0.42,1.0,smoothstep(0.008,0.14,huAlum));\n" +
          // Primary cuticle highlight is soft and dry so dark hair never reads as wet tar under fluorescents.
          "vec3 huLc=mix(directLight.color,vec3(dot(directLight.color,vec3(0.3333))),0.5);\n" +
          "vec3 huRcol=mix(vec3(1.0),huTint,0.38)*HU_SPEC_R*huDry;\n" +
          "reflectedLight.directSpecular+=huLc*huOcc*huSpecMask*(huRcol*huKK(huT1,H,72.0)+huTint*HU_SPEC_TRT*huKK(huT2,H,22.0));\n" +
          // Light from behind the head scatters forward through the outer strands.
          "float huRim=pow(saturate(dot(geometryViewDir,-L)*0.5+0.5),5.0)*pow(1.0-saturate(abs(dot(geometryNormal,geometryViewDir))),2.0);\n" +
          "reflectedLight.directDiffuse+=directLight.color*huTint*huRim*HU_RIM;\n" +
          "}\n#undef RE_Direct\n#define RE_Direct RE_Direct_HumanHair\n",
        normal_fragment_maps:
          // Hair cards are lit the same from both sides: undo the back-face normal flip.
          "{\n#ifdef DOUBLE_SIDED\nnormal*=faceDirection;\n#endif\n" +
          "vec3 huV=normalize(vViewPosition);vec3 huPx=dFdx(vViewPosition);vec3 huPy=dFdy(vViewPosition);vec3 huNf=normalize(cross(huPx,huPy));\n" +
          "huT=normalize((viewMatrix*vec4(0.06,1.0,0.04,0.0)).xyz);\n#ifdef USE_MAP\n{vec2 huSt0=dFdx(vMapUv);vec2 huSt1=dFdy(vMapUv);\n" +
          // Strand tangent = the UV axis the strands run along (v on cards; u or neither on some unwrapped scalps,
          // where the fallback is the downward flow over the head).
          "vec2 huSa=uHumanStrandAxis<0.5?vec2(huSt0.y,huSt1.y):vec2(huSt0.x,huSt1.x);\n" +
          "vec3 huBt=cross(huNf,huPy)*huSa.x+cross(huPx,huNf)*huSa.y;if(uHumanStrandAxis<1.5&&dot(huBt,huBt)>1e-18)huT=normalize(huBt);}\n#endif\n" +
          "#ifndef HU_GROOM\nnormal=normalize(mix(normal,normalize(vHuDome),HU_DOME));\n#endif\n" +
          "huT=normalize(huT-normal*dot(normal,huT)+huT*0.02);\n" +
          "huAo=huRoot*mix(0.76,1.0,smoothstep(0.15,0.65,huStrand));\n" +
          // Generic cards have no baked occlusion: top layers are lit, under layers are shaded.
          "#ifndef HU_GROOM\nhuAo*=mix(0.50,1.0,smoothstep(-0.55,0.55,inverseTransformDirection(normal,viewMatrix).y));\n#endif\n}",
        lights_fragment_end:
          // Soft overhead light still draws highlight bands across hair: run both lobes once more for the
          // ambient light, treated as a broad source above and slightly in front of the viewer.
          "{vec3 huLe=normalize(normalize((viewMatrix*vec4(0.0,1.0,0.0,0.0)).xyz)*0.85+geometryViewDir*0.40);vec3 huHe=normalize(huLe+geometryViewDir);\n" +
          "vec3 huAmb=(irradiance+iblIrradiance)*RECIPROCAL_PI;vec3 huTintE=clamp(material.diffuseContribution*2.2+0.025,0.0,1.0);\n" +
          "float huAlumH=dot(material.diffuseContribution,vec3(0.2126,0.7152,0.0722));\n" +
          "float huDryE=mix(0.42,1.0,smoothstep(0.008,0.14,huAlumH));\n" +
          "float huSilverCalm=1.0-0.58*smoothstep(0.06,0.24,huAlumH);\n" +
          "vec3 huT1e=normalize(huT+geometryNormal*(-0.10+(huStrand-0.5)*0.30));vec3 huT2e=normalize(huT+geometryNormal*(0.14+(huStrand-0.5)*0.44));\n" +
          "reflectedLight.directSpecular+=huAmb*HU_ENV_SPEC*huSpecMask*mix(0.55,1.0,huSilverCalm)*saturate(dot(geometryNormal,huLe)*1.4+0.45)*(mix(vec3(1.0),huTintE,0.38)*HU_SPEC_R*huDryE*huKK(huT1e,huHe,52.0)+huTintE*HU_SPEC_TRT*huKK(huT2e,huHe,18.0));\n" +
          // Thin outer strands let ambient light through, so silhouettes lighten instead of outlining dark (including pre-dawn sky).
          "float huAmbLum=dot(huAmb,vec3(0.2126,0.7152,0.0722));" +
          "vec3 huRimLight=max(huAmb,vec3(0.055,0.045,0.040)*(1.0-smoothstep(0.04,0.22,huAmbLum)));" +
          "reflectedLight.directDiffuse+=huRimLight*huTintE*pow(1.0-abs(dot(geometryNormal,geometryViewDir)),2.6)*HU_ENV_RIM*huSilverCalm;\n" +
          "reflectedLight.directDiffuse*=huAo;reflectedLight.indirectDiffuse*=huAo;reflectedLight.directSpecular*=huAo;" +
          "reflectedLight.indirectSpecular*=huAo*0.06;}"
      }),
      defines: "#define HU_SPEC_R 0.011\n#define HU_SPEC_TRT 0.024\n#define HU_RIM 0.08\n#define HU_DOME 0.30\n#define HU_ENV_SPEC 0.30\n#define HU_ENV_RIM 0.16\n"
    }),
    eye: Object.freeze({
      globals: "uniform vec3 uHumanIris;uniform vec3 uHumanIris2;uniform vec4 uHumanIrisColor;uniform float uHumanEyeBaked;\nvec3 huNg;vec3 huRadV=vec3(0.0);float huIris=0.0;float huRad=0.0;float huCatch=0.0;\n",
      replace: Object.freeze({
        map_fragment:
          "#ifdef USE_MAP\n{\n" +
          // Some eye textures hold both eyes: use whichever iris this fragment is nearer to.
          "vec3 huI=distance(vMapUv,uHumanIris2.xy)<distance(vMapUv,uHumanIris.xy)?uHumanIris2:uHumanIris;\n" +
          "vec2 huC=vMapUv-huI.xy;huRad=length(huC)/huI.z;huIris=1.0-smoothstep(0.80,1.02,huRad);\n" +
          // Tangent frame from screen-space derivatives, as Three.js does for normal maps without tangents.
          "vec3 huN=normalize(vNormal);vec3 huQ0=dFdx(-vViewPosition);vec3 huQ1=dFdy(-vViewPosition);vec2 huSt0=dFdx(vMapUv);vec2 huSt1=dFdy(vMapUv);\n" +
          "vec3 huQ1p=cross(huQ1,huN);vec3 huQ0p=cross(huN,huQ0);vec3 huTt=huQ1p*huSt0.x+huQ0p*huSt1.x;vec3 huBt=huQ1p*huSt0.y+huQ0p*huSt1.y;\n" +
          "float huDet=max(dot(huTt,huTt),dot(huBt,huBt));float huSc=huDet==0.0?0.0:inversesqrt(huDet);\n" +
          "vec3 huV=normalize(vViewPosition);huRadV=(huTt*huC.x+huBt*huC.y)*huSc/huI.z;\n" +
          // The iris sits behind the cornea: slide it against the view direction, pinned at the limbus.
          "vec2 huPar=vec2(dot(huV,huTt),dot(huV,huBt))*huSc/max(dot(huV,huN),0.40);\n" +
          // Catchlight: a soft-box reflection held up and to the side of the pupil in screen terms, drifting with the view.
          "vec3 huUpV=normalize((viewMatrix*vec4(0.0,1.0,0.0,0.0)).xyz);vec3 huRtV=normalize(cross(huUpV,huV));\n" +
          "vec2 huUpUv=vec2(dot(huUpV,huTt),dot(huUpV,huBt))*huSc;vec2 huRtUv=vec2(dot(huRtV,huTt),dot(huRtV,huBt))*huSc;\n" +
          "vec2 huQ=huC/huI.z-huPar*0.45;vec2 huQ1c=vec2(dot(huQ,huRtUv),dot(huQ,huUpUv))-vec2(-0.30,0.14);vec2 huQ2c=vec2(dot(huQ,huRtUv),dot(huQ,huUpUv))-vec2(0.26,-0.30);\n" +
          "huCatch=(1.0-smoothstep(0.020,0.075,length(max(abs(huQ1c)-vec2(0.038,0.024),0.0))))+0.14*(1.0-smoothstep(0.03,0.07,length(huQ2c)));\n" +
          "vec2 huUv=vMapUv-huPar*huI.z*HU_IRIS_DEPTH*huIris*(1.0-huRad*huRad*0.55);\n" +
          "vec4 sampledDiffuseColor=texture2D(map,huUv);\n" +
          "vec2 huC2=huUv-huI.xy;float huR2=length(huC2)/huI.z;\n" +
          // The iris is drawn procedurally so it stays sharp at any distance; the texture only supplies the sclera
          // and, when the material name gives no eye color, the base hue.
          "float huIm=1.0-smoothstep(0.93,1.04,huR2);\nif(huIm>0.0&&uHumanEyeBaked<0.5){\n" +
          "vec2 huD=huC2/max(length(huC2),1e-5);\n" +
          "vec3 huCb=uHumanIrisColor.a>0.5?uHumanIrisColor.rgb:texture2D(map,huI.xy+huD*huI.z*0.62,2.0).rgb*1.2;\n" +
          // Radial stroma fibers at three widths.
          "float huF1=huN3(vec3(huD*3.5,huR2*1.2));float huF2=huN3(vec3(huD*10.0,huR2*2.0+4.0));float huF3=huN3(vec3(huD*23.0,huR2*3.0+9.0));\n" +
          "float huFib=huF1*0.40+huF2*0.35+huF3*0.25;\n" +
          // Collarette: the jagged ridge between the warmer pupillary zone and the outer ciliary zone.
          "float huCol=0.42+0.10*(huN3(vec3(huD*1.6,0.5))-0.5)+0.05*(huF2-0.5);float huInner=1.0-smoothstep(huCol-0.04,huCol+0.05,huR2);\n" +
          "vec3 huIr=mix(huCb,huCb*vec3(1.45,1.18,0.78)+vec3(0.03,0.016,0.0),huInner*0.40);\n" +
          "huIr*=0.32+1.05*huFib;huIr*=1.0+0.22*exp(-pow((huR2-huCol)/0.06,2.0))*(0.5+huF3);\n" +
          // Crypts: dark pits in the outer zone.
          "huIr*=1.0-0.45*smoothstep(0.60,0.80,huN3(vec3(huD*5.0,huR2*4.0+3.0)))*smoothstep(huCol,huCol+0.12,huR2);\n" +
          // Limbal ring, then a crisp, slightly irregular pupil.
          "huIr*=1.0-0.70*smoothstep(0.70,1.0,huR2);\n" +
          "huIr=mix(vec3(0.003),huIr,smoothstep(HU_PUPIL-0.012,HU_PUPIL+0.018,huR2+(huF2-0.5)*0.025));\n" +
          "sampledDiffuseColor.rgb=mix(sampledDiffuseColor.rgb,huIr,huIm);}\n" +
          // Pull the sclera toward a neutral, slightly warm white.
          "sampledDiffuseColor.rgb=mix(sampledDiffuseColor.rgb,mix(sampledDiffuseColor.rgb,vec3(dot(sampledDiffuseColor.rgb,vec3(0.3333)))*vec3(1.03,0.985,0.94),HU_SCLERA_NEUTRAL),(1.0-huIm)*(1.0-uHumanEyeBaked));\n" +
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
          // The iris and pupil sit behind the cornea, so the surface layer adds no haze of its own there.
          "reflectedLight.directDiffuse*=huLid;reflectedLight.indirectDiffuse*=huLid;reflectedLight.directSpecular*=huLid*(1.0-0.97*huIris);reflectedLight.indirectSpecular*=huLid*(1.0-0.97*huIris);\n" +
          // Keep the room reflection in the tear film below the level where it hazes over the iris.
          // True catchlights: keep the tear film's reflection of sources much brighter than the ambient level
          // (windows, lamps, sky) at full strength and hold the dim rest of the room to a faint sheen.
          "float huKey=0.0;\n#ifdef USE_CLEARCOAT\n{float huRefl=dot(clearcoatSpecularIndirect,vec3(0.3333))/0.04;\n" +
          "huKey=smoothstep(1.6*huAmb,5.0*huAmb,huRefl);\n" +
          "clearcoatSpecularIndirect*=huLid*mix(HU_TEAR_REFLECTION,HU_TEAR_KEY,huKey);clearcoatSpecularDirect*=huLid;}\n#endif\n" +
          // Painted soft box only as a fallback where the environment offers no bright source to reflect.
          "reflectedLight.indirectSpecular+=vec3(1.0,0.98,0.95)*min(huAmb*HU_CATCHLIGHT,1.4)*huCatch*huLid*HU_CATCH_FALLBACK*(1.0-huKey);}"
      }),
      defines: "#define HU_IRIS_DEPTH 0.10\n#define HU_CORNEA_BULGE 0.8\n#define HU_IRIS_ROUGHNESS 0.70\n#define HU_TEAR_ROUGHNESS 0.035\n#define HU_TEAR_REFLECTION 0.048\n#define HU_TEAR_KEY 1.0\n#define HU_CATCH_FALLBACK 0.34\n#define HU_PUPIL 0.31\n#define HU_SCLERA_NEUTRAL 0.45\n#define HU_LID_SHADOW 0.74\n#define HU_CATCHLIGHT 3.0\n"
    })
  });

  function patchHumanShader(shader, kind, uniforms, variantDefines) {
    const spec = HUMAN_SHADER_PATCHES[kind];
    if (!spec || !shader || typeof shader.vertexShader !== "string" || typeof shader.fragmentShader !== "string") return false;
    let frag = shader.fragmentShader;
    let vert = shader.vertexShader;
    if (frag.indexOf("vHuObj") !== -1) return false;
    if (vert.indexOf("#include <common>") === -1 || vert.indexOf("#include <begin_vertex>") === -1) return false;
    if (frag.indexOf("#include <common>") === -1 || frag.indexOf("#include <lights_physical_pars_fragment>") === -1) return false;

    shader.vertexShader = vert
      .replace("#include <common>", "#include <common>\n" + (variantDefines || "") + "varying vec3 vHuObj;" + (spec.vertGlobals || ""))
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvHuObj=position;" + (spec.vertBody || ""));

    frag = frag.replace("#include <common>", "#include <common>\n" + (variantDefines || "") + spec.defines + GLSL_NOISE + spec.globals);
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

  // One shared switch for the costly close-up terms; see setDetail().
  const detailUniform = { value: 1 };

  // 0 skips the skin micro-relief loop, 1 restores it. A uniform, so there is no recompile.
  function setDetail(level) {
    detailUniform.value = level > 0 ? 1 : 0;
    return detailUniform.value;
  }

  // Per-material state for work deferred to the first real draw (see installHumanShader).
  const lazyStore = new WeakMap();

  // Installed materials and their uniform holders. A WeakMap, not material.userData, because
  // userData is copied to clones that do not carry onBeforeCompile.
  const uniformStore = new WeakMap();

  // Baked skin maps per material (R curvature, G thickness, B cavity). A WeakMap: a Texture in userData
  // would be serialized by Material.clone.
  const skinCtStore = new WeakMap();
  const clothDawnStore = new WeakMap();

  const CLOTH_DAWN_SNIPPET =
    "{float huClothAmb=dot((irradiance+iblIrradiance)*RECIPROCAL_PI,vec3(0.2126,0.7152,0.0722));\n" +
    "float huClothAlb=max(dot(material.diffuseColor,vec3(0.2126,0.7152,0.0722)),0.014);\n" +
    "float huClothDir=dot(reflectedLight.directDiffuse,vec3(0.2126,0.7152,0.0722))/huClothAlb;\n" +
    "float huClothDim=1.0-smoothstep(0.08,0.34,huClothAmb+huClothDir*0.40);\n" +
    "if(huClothDim>0.001){float huCNdv=saturate(dot(geometryNormal,geometryViewDir));\n" +
    "float huCRim=pow(1.0-huCNdv,2.1);\n" +
    "vec3 huCBase=max(material.diffuseColor,vec3(0.036,0.034,0.034));\n" +
    "reflectedLight.indirectDiffuse+=huClothDim*(huCBase*vec3(0.46,0.34,0.23)*(0.56+1.15*huCRim)+vec3(0.064,0.046,0.029)*huCRim);}}";

  function patchCrewClothDawnShader(shader) {
    if (!shader || typeof shader.fragmentShader !== "string") return false;
    if (shader.fragmentShader.indexOf("huClothDim") !== -1) return false;
    const inc = "#include <lights_fragment_end>";
    if (shader.fragmentShader.indexOf(inc) === -1) return false;
    shader.fragmentShader = shader.fragmentShader.replace(inc, inc + "\n" + CLOTH_DAWN_SNIPPET);
    return true;
  }

  // Lifts pre-dawn dark-cloth shadows and sodium rim on crew garments while leaving indoor blacks completely untouched.
  function installCrewClothDawnLift(mat) {
    if (!mat || (!mat.isMeshStandardMaterial && !mat.isMeshPhysicalMaterial)) return false;
    if (clothDawnStore.has(mat)) return false;
    if (!RE_CREW_CLOTH.test(mat.name || "")) return false;
    clothDawnStore.set(mat, true);
    const prevOnBeforeCompile = typeof mat.onBeforeCompile === "function" ? mat.onBeforeCompile : null;
    const prevKeyFn = typeof mat.customProgramCacheKey === "function" ? mat.customProgramCacheKey : null;
    const tag = CACHE_TAG + "cloth_dawn";
    mat.customProgramCacheKey = function () {
      let base = "";
      if (prevKeyFn) {
        try { base = String(prevKeyFn.call(this) || ""); } catch (_e) { base = ""; }
      }
      return base ? base + "|" + tag : tag;
    };
    mat.onBeforeCompile = function (shader, renderer) {
      if (prevOnBeforeCompile) prevOnBeforeCompile.call(this, shader, renderer);
      patchCrewClothDawnShader(shader);
    };
    mat.needsUpdate = true;
    return true;
  }

  // The map is a compile-time variant, so setting it recompiles the material once.
  function setSkinCtMap(mat, tex) {
    if (!mat || !tex) return false;
    skinCtStore.set(mat, tex);
    const u = uniformStore.get(mat);
    if (u && u.uHumanSkinCT) u.uHumanSkinCT.value = tex;
    mat.needsUpdate = true;
    return true;
  }

  /*
   * Loads each skin material's baked map from a GLTFLoader result. The asset names it with
   * material extras epiphany_skin_ct = an index into gltf.images (no texture entry), on the albedo's UVs.
   * Resolves to the number of materials wired.
   */
  function loadSkinCtMaps(THREE, gltf) {
    const parser = gltf && gltf.parser;
    if (!parser || !gltf.scene) return Promise.resolve(0);
    const mats = new Set();
    gltf.scene.traverse(function (o) {
      const list = o.isMesh ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
      for (const m of list) if (m && m.userData && typeof m.userData.epiphany_skin_ct === "number") mats.add(m);
    });
    return Promise.all(Array.from(mats).map(function (m) {
      return parser.loadImageSource(m.userData.epiphany_skin_ct, parser.textureLoader).then(function (tex) {
        tex.name = "human_skin_ct";
        tex.flipY = false;
        tex.colorSpace = THREE.NoColorSpace;
        tex.channel = m.map ? m.map.channel : 0;
        if (m.map) { tex.wrapS = m.map.wrapS; tex.wrapT = m.map.wrapT; tex.minFilter = m.map.minFilter; tex.magFilter = m.map.magFilter; }
        tex.needsUpdate = true;
        return setSkinCtMap(m, tex) ? 1 : 0;
      });
    })).then(function (r) { return r.reduce(function (a, b) { return a + b; }, 0); });
  }

  function getHumanUniforms(mat) {
    return (mat && uniformStore.get(mat)) || null;
  }

  /*
   * Finds up to two irises in an eye texture (RGBA bytes, row 0 = v 0): each is a compact dark
   * pupil blob ringed by iris and then pale sclera. Returns [[u, v, radius], ...] in UV units,
   * largest pupil first. Eye textures differ per asset (one centered eye, or both eyes side by side).
   */
  function detectIrises(px, w, h) {
    const lum = new Float32Array(w * h);
    const seen = new Uint8Array(w * h);
    for (let i = 0; i < w * h; i++) lum[i] = (px[i * 4] + px[i * 4 + 1] + px[i * 4 + 2]) / 765;
    const isSclera = function (i) {
      const r = px[i * 4], g = px[i * 4 + 1], b = px[i * 4 + 2];
      const mx = Math.max(r, g, b);
      return lum[i] > 0.40 && mx - Math.min(r, g, b) < 0.32 * mx;
    };
    const blobs = [];
    const stack = [];
    for (let start = 0; start < w * h; start++) {
      if (seen[start] || lum[start] >= 0.07) continue;
      let area = 0, sx = 0, sy = 0, x0 = w, x1 = 0, y0 = h, y1 = 0;
      stack.push(start);
      seen[start] = 1;
      while (stack.length) {
        const i = stack.pop();
        const x = i % w, y = (i - x) / w;
        area++; sx += x; sy += y;
        if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
        const nb = [x > 0 ? i - 1 : -1, x < w - 1 ? i + 1 : -1, y > 0 ? i - w : -1, y < h - 1 ? i + w : -1];
        for (let k = 0; k < 4; k++) {
          const j = nb[k];
          if (j >= 0 && !seen[j] && lum[j] < 0.07) { seen[j] = 1; stack.push(j); }
        }
      }
      const bw = x1 - x0 + 1, bh = y1 - y0 + 1;
      // A pupil is a filled disc: reject rings, streaks and dark texture corners.
      if (area < 4 || area < 0.6 * bw * bh || bw > 2 * bh || bh > 2 * bw || bw > 0.4 * w) continue;
      blobs.push({ area: area, cx: sx / area + 0.5, cy: sy / area + 0.5 });
    }
    blobs.sort(function (a, b) { return b.area - a.area; });
    const out = [];
    for (let bi = 0; bi < blobs.length && out.length < 2; bi++) {
      const b = blobs[bi];
      const dists = [];
      for (let d = 0; d < 16; d++) {
        const dx = Math.cos(d * Math.PI / 8), dy = Math.sin(d * Math.PI / 8);
        for (let t = 1; t < 0.5 * w; t += 0.5) {
          const x = Math.floor(b.cx + dx * t), y = Math.floor(b.cy + dy * t);
          if (x < 0 || y < 0 || x >= w || y >= h) break;
          if (isSclera(y * w + x)) { dists.push(t); break; }
        }
      }
      if (dists.length < 10) continue;
      dists.sort(function (a, c) { return a - c; });
      const r = dists[dists.length >> 1];
      if (r < 2 || r > 0.45 * w) continue;
      out.push([b.cx / w, b.cy / h, r / w]);
    }
    return out;
  }

  // Returns null outside a browser or when the image cannot be read.
  function detectIrisesFromTexture(tex) {
    const N = 128;
    const px = readTexturePixels(tex, N);
    if (!px) return null;
    const found = detectIrises(px, N, N);
    if (tex.flipY) for (let i = 0; i < found.length; i++) found[i][1] = 1 - found[i][1];
    return found.length ? found : null;
  }

  // Iris layout: material.userData.humanEye (also settable as glTF material extras), else detected, else centered.
  function resolveIrises(mat) {
    const cfg = (mat.userData && mat.userData.humanEye) || {};
    let list = null;
    if (Array.isArray(cfg.irises) && cfg.irises.length) list = cfg.irises;
    else if (typeof cfg.irisU === "number" || typeof cfg.irisV === "number" || typeof cfg.irisRadius === "number") {
      list = [[
        typeof cfg.irisU === "number" ? cfg.irisU : DEFAULT_IRIS[0],
        typeof cfg.irisV === "number" ? cfg.irisV : DEFAULT_IRIS[1],
        typeof cfg.irisRadius === "number" ? cfg.irisRadius : DEFAULT_IRIS[2]
      ]];
    } else list = detectIrisesFromTexture(mat.map) || [DEFAULT_IRIS];
    const a = list[0].slice(0, 3);
    return [a, (list[1] || a).slice(0, 3)];
  }

  // Linear albedo of the outer iris by eye color name; the shader adds fibers, collarette and limbal ring.
  const IRIS_COLORS = Object.freeze({
    espresso: [0.132, 0.062, 0.024],
    brown: [0.155, 0.072, 0.026],
    amber: [0.34, 0.19, 0.05],
    hazel: [0.19, 0.135, 0.055],
    green: [0.125, 0.165, 0.085],
    blue: [0.135, 0.20, 0.29],
    gray: [0.24, 0.27, 0.29]
  });

  // [r, g, b, 1] from material.userData.humanEye.color or the material name; [0, 0, 0, 0] means "use the texture".
  function resolveIrisColor(mat) {
    const cfg = (mat.userData && mat.userData.humanEye) || {};
    if (Array.isArray(cfg.color) && cfg.color.length >= 3) return [cfg.color[0], cfg.color[1], cfg.color[2], 1];
    const tag = (mat.name || "").toLowerCase();
    for (const key in IRIS_COLORS) {
      if (tag.indexOf(key) !== -1) return IRIS_COLORS[key].concat(1);
    }
    return [0, 0, 0, 0];
  }

  /*
   * Which UV axis hair strands run along in a hair texture (RGBA bytes): 0 = v, 1 = u, 2 = neither
   * (strand direction varies over the texture). Brightness changes fastest across strands.
   */
  function detectStrandAxis(px, w, h) {
    let gx = 0, gy = 0;
    const L = function (x, y) { const i = (y * w + x) * 4; return (px[i] + px[i + 1] + px[i + 2]) * (px[i + 3] / 255); };
    for (let y = 0; y < h - 1; y++) {
      for (let x = 0; x < w - 1; x++) {
        const c = L(x, y);
        gx += Math.abs(L(x + 1, y) - c);
        gy += Math.abs(L(x, y + 1) - c);
      }
    }
    if (gx > gy * 1.5) return 0;
    if (gy > gx * 1.5) return 1;
    return 2;
  }

  function readTexturePixels(tex, n) {
    try {
      if (!tex || !tex.image || typeof document === "undefined") return null;
      const canvas = document.createElement("canvas");
      canvas.width = n;
      canvas.height = n;
      const ctx = canvas.getContext("2d", { willReadFrequently: true });
      ctx.drawImage(tex.image, 0, 0, n, n);
      return ctx.getImageData(0, 0, n, n).data;
    } catch (_e) {
      return null;
    }
  }

  const jsFract = function (v) { return v - Math.floor(v); };
  const jsSmooth = function (a, b, x) { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  function jsHash3(x, y, z) {
    x = jsFract(x * 0.1031); y = jsFract(y * 0.1031); z = jsFract(z * 0.1031);
    const d = x * (y + 33.33) + y * (z + 33.33) + z * (x + 33.33);
    return jsFract((x + d + y + d) * (z + d));
  }
  function jsNoise3(x, y, z) {
    const ix = Math.floor(x), iy = Math.floor(y), iz = Math.floor(z);
    let fx = x - ix, fy = y - iy, fz = z - iz;
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy); fz = fz * fz * (3 - 2 * fz);
    const l = function (a, b, t) { return a + (b - a) * t; };
    return l(
      l(l(jsHash3(ix, iy, iz), jsHash3(ix + 1, iy, iz), fx), l(jsHash3(ix, iy + 1, iz), jsHash3(ix + 1, iy + 1, iz), fx), fy),
      l(l(jsHash3(ix, iy, iz + 1), jsHash3(ix + 1, iy, iz + 1), fx), l(jsHash3(ix, iy + 1, iz + 1), jsHash3(ix + 1, iy + 1, iz + 1), fx), fy),
      fz);
  }
  const srgbToLinear = function (c) { c /= 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
  const linearToSrgb = function (c) { c = Math.min(1, Math.max(0, c)); return Math.round(255 * (c <= 0.0031308 ? c * 12.92 : 1.055 * Math.pow(c, 1 / 2.4) - 0.055)); };

  /*
   * Paints the procedural iris (the same recipe as the eye shader) into a copy of an eye texture, so
   * renderers that ignore onBeforeCompile, the GPU path tracer above all, show the same eyes.
   * src: sRGB RGBA bytes, n x n. irises: [[u, v, radius], ...]. color: [r, g, b, useColor] linear.
   * seed varies the fiber pattern per material.
   */
  function bakeEyePixels(src, n, irises, color, seed) {
    const out = new Uint8Array(src.length);
    out.set(src);
    const sd = seed || 0;
    for (let y = 0; y < n; y++) {
      for (let x = 0; x < n; x++) {
        const u = (x + 0.5) / n, v = (y + 0.5) / n;
        let I = irises[0];
        if (irises[1] && Math.hypot(u - irises[1][0], v - irises[1][1]) < Math.hypot(u - I[0], v - I[1])) I = irises[1];
        const cx = u - I[0], cy = v - I[1];
        const len = Math.hypot(cx, cy), r = len / I[2];
        const i = (y * n + x) * 4;
        let R = srgbToLinear(src[i]), G = srgbToLinear(src[i + 1]), B = srgbToLinear(src[i + 2]);
        const im = 1 - jsSmooth(0.93, 1.04, r);
        // Sclera: pull toward a neutral, slightly warm white.
        const g = (R + G + B) / 3, sn = 0.45 * (1 - im);
        R += (g * 1.03 - R) * sn; G += (g * 0.985 - G) * sn; B += (g * 0.94 - B) * sn;
        if (im > 0) {
          const dx = cx / Math.max(len, 1e-5), dy = cy / Math.max(len, 1e-5);
          let cb = color;
          if (!(color[3] > 0.5)) {
            const sx = Math.min(n - 1, Math.max(0, Math.floor((I[0] + dx * I[2] * 0.62) * n)));
            const sy = Math.min(n - 1, Math.max(0, Math.floor((I[1] + dy * I[2] * 0.62) * n)));
            const j = (sy * n + sx) * 4;
            cb = [srgbToLinear(src[j]) * 1.2, srgbToLinear(src[j + 1]) * 1.2, srgbToLinear(src[j + 2]) * 1.2];
          }
          const f1 = jsNoise3(dx * 3.5 + sd, dy * 3.5, r * 1.2), f2 = jsNoise3(dx * 10 + sd, dy * 10, r * 2 + 4), f3 = jsNoise3(dx * 23 + sd, dy * 23, r * 3 + 9);
          const fib = f1 * 0.40 + f2 * 0.35 + f3 * 0.25;
          const col = 0.42 + 0.10 * (jsNoise3(dx * 1.6 + sd, dy * 1.6, 0.5) - 0.5) + 0.05 * (f2 - 0.5);
          const inner = (1 - jsSmooth(col - 0.04, col + 0.05, r)) * 0.40;
          let ir = [cb[0] + (cb[0] * 1.45 + 0.03 - cb[0]) * inner, cb[1] + (cb[1] * 1.18 + 0.016 - cb[1]) * inner, cb[2] + (cb[2] * 0.78 - cb[2]) * inner];
          let k = (0.32 + 1.05 * fib) * (1 + 0.22 * Math.exp(-Math.pow((r - col) / 0.06, 2)) * (0.5 + f3));
          k *= 1 - 0.45 * jsSmooth(0.60, 0.80, jsNoise3(dx * 5 + sd, dy * 5, r * 4 + 3)) * jsSmooth(col, col + 0.12, r);
          k *= 1 - 0.70 * jsSmooth(0.70, 1.0, r);
          const pup = jsSmooth(0.31 - 0.012, 0.31 + 0.018, r + (f2 - 0.5) * 0.025);
          ir = [0.003 + (ir[0] * k - 0.003) * pup, 0.003 + (ir[1] * k - 0.003) * pup, 0.003 + (ir[2] * k - 0.003) * pup];
          R += (ir[0] - R) * im; G += (ir[1] - G) * im; B += (ir[2] - B) * im;
        }
        out[i] = linearToSrgb(R); out[i + 1] = linearToSrgb(G); out[i + 2] = linearToSrgb(B);
      }
    }
    return out;
  }

  const EYE_BAKE_SIZE = 512;
  // Baked eye pixels per source texture, so later scene rigs only re-create the GPU texture.
  const eyeBakeCache = new WeakMap();

  function nameSeed(name) {
    let h = 0;
    for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) % 9973;
    return h * 0.37;
  }

  // Groom cards share the hair atlas (see the header comment); userData.humanHair.groom overrides.
  function isGroomMaterial(mat) {
    const cfg = mat.userData && mat.userData.humanHair;
    if (cfg && typeof cfg.groom === "boolean") return cfg.groom;
    return !!(mat.map && /hair_atlas/i.test(mat.map.name || ""));
  }

  function installHumanShader(mat, kind, opts) {
    if (!mat || !HUMAN_SHADER_PATCHES[kind]) return false;
    if (uniformStore.has(mat)) return false;
    if (!mat.userData) mat.userData = {};

    const uniforms = {};
    if (kind === "skin") {
      uniforms.uHumanSkinLut = { value: null };
      uniforms.uHumanDetail = detailUniform;
      uniforms.uHumanSkinCT = { value: skinCtStore.get(mat) || null };
    }
    if (kind === "eye") {
      uniforms.uHumanIris = { value: DEFAULT_IRIS.slice() };
      uniforms.uHumanIris2 = { value: DEFAULT_IRIS.slice() };
      uniforms.uHumanIrisColor = { value: resolveIrisColor(mat) };
      uniforms.uHumanEyeBaked = { value: 0 };
    }
    const groom = kind === "hair" && !!(opts && opts.groom);
    if (kind === "hair") {
      // Groom cards always run along v; other hair textures are measured.
      const cfgAxis = mat.userData.humanHair && mat.userData.humanHair.strandAxis;
      uniforms.uHumanStrandAxis = { value: typeof cfgAxis === "number" ? cfgAxis : 0 };
    }
    uniformStore.set(mat, uniforms);

    /*
     * Texture measurements and the eye bake read pixels back through a canvas, so they wait until the
     * material is first drawn in a scene that has a PBR rig (scene.userData.__epiphanyPbrRig) or opts in
     * with scene.userData.humanShaders. A scene without characters, the garage, never pays for them, and
     * neither does the load-time warm-up render of the crew GLB.
     */
    const lazy = { measured: false, pendingRig: null };
    lazyStore.set(mat, lazy);
    const prevOnBeforeRender = Object.prototype.hasOwnProperty.call(mat, "onBeforeRender") ? mat.onBeforeRender : null;
    mat.onBeforeRender = function (renderer, scene) {
      if (prevOnBeforeRender) prevOnBeforeRender.apply(this, arguments);
      if (lazy.measured && !lazy.pendingRig) return;
      const sd = scene && scene.userData;
      if (!sd || !(sd.__epiphanyPbrRig || sd.humanShaders)) return;
      if (!lazy.measured) {
        lazy.measured = true;
        if (kind === "eye") {
          const irises = resolveIrises(mat);
          for (let i = 0; i < 3; i++) { uniforms.uHumanIris.value[i] = irises[0][i]; uniforms.uHumanIris2.value[i] = irises[1][i]; }
        } else if (kind === "hair" && !groom && !(mat.userData.humanHair && typeof mat.userData.humanHair.strandAxis === "number")) {
          const px = readTexturePixels(mat.map, 128);
          if (px) uniforms.uHumanStrandAxis.value = detectStrandAxis(px, 128, 128);
        }
      }
      if (lazy.pendingRig) {
        const rig = lazy.pendingRig;
        lazy.pendingRig = null;
        rig.activate(mat, uniforms, kind);
      }
    };
    const variantDefines = groom ? "#define HU_GROOM\n" : "";

    const prevOnBeforeCompile = typeof mat.onBeforeCompile === "function" ? mat.onBeforeCompile : null;
    const prevKeyFn = typeof mat.customProgramCacheKey === "function" ? mat.customProgramCacheKey : null;
    const hasCt = function () { return kind === "skin" && skinCtStore.has(mat); };
    const cacheTag = CACHE_TAG + kind + (groom ? "_groom" : "");

    mat.userData.__epiphanyHumanKind = kind;
    if (groom) mat.userData.__epiphanyHumanGroom = true;
    mat.customProgramCacheKey = function () {
      let base = "";
      if (prevKeyFn) {
        try { base = String(prevKeyFn.call(this) || ""); } catch (_e) { base = ""; }
      }
      const tag = cacheTag + (hasCt() ? "_ct" : "");
      return base ? base + "|" + tag : tag;
    };
    mat.onBeforeCompile = function (shader, renderer) {
      if (prevOnBeforeCompile) prevOnBeforeCompile.call(this, shader, renderer);
      patchHumanShader(shader, kind, uniforms, variantDefines + (hasCt() ? "#define HU_SKIN_CT\n" : ""));
    };

    if (kind === "hair") {
      // Groom hair cards carry baked strand alpha and a solid scalp undercap: keep depthWrite on with MSAA
      // alpha-to-coverage so overlapping cards and scalp never depth-sort inside out.
      if (groom) {
        mat.transparent = false;
        mat.depthWrite = true;
        if (!(mat.alphaTest > 0)) mat.alphaTest = 0.24;
        mat.alphaToCoverage = true;
      } else if (mat.transparent !== true && mat.alphaToCoverage !== true) {
        // Opaque hair gets alpha-to-coverage edges under MSAA.
        mat.alphaToCoverage = true;
      }
      // Standard properties, for renderers that ignore this shader (the GPU path tracer): a smooth dielectric
      // turns hair into white plastic at grazing angles, and brow and lash cards black out the eye sockets.
      if (typeof mat.roughness === "number" && mat.roughness < 0.74) mat.roughness = 0.74;
      if (typeof mat.specularIntensity === "number" && mat.specularIntensity > 0.20) mat.specularIntensity = 0.20;
      if (/brow|lash/i.test(mat.name || "")) mat.castShadow = false;
    }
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
    const bakedEyes = [];
    const pendingEyes = [];
    // Called from the material's first draw in a real scene: build and bind what this rig owns.
    const rigApi = {
      activate: function (mat, u, kind) {
        if (disposed) return;
        if (kind === "skin" && u.uHumanSkinLut) {
          if (!lut) lut = createSkinLutTexture(THREE, o.lutSize);
          u.uHumanSkinLut.value = lut;
          bound.push(u.uHumanSkinLut);
        } else if (kind === "eye") bakeEye(mat, u);
      }
    };
    const stats = { skin: 0, hair: 0, eye: 0, eyesBaked: 0 };

    // Swaps the eye's map for a copy with the iris painted in; restored and disposed with the rig.
    function bakeEye(mat, u) {
      const src = mat.map;
      if (!src || src.__epiphanyHumanBakedEye) return;
      let px = eyeBakeCache.get(src);
      if (!px) {
        const raw = readTexturePixels(src, EYE_BAKE_SIZE);
        if (!raw) return;
        const irises = [u.uHumanIris.value, u.uHumanIris2.value].map(function (i) { return [i[0], src.flipY ? 1 - i[1] : i[1], i[2]]; });
        px = bakeEyePixels(raw, EYE_BAKE_SIZE, irises, u.uHumanIrisColor.value, nameSeed(mat.name || ""));
        eyeBakeCache.set(src, px);
      }
      const tex = new THREE.DataTexture(px, EYE_BAKE_SIZE, EYE_BAKE_SIZE, THREE.RGBAFormat);
      tex.name = "human_r18_eye_baked";
      tex.__epiphanyHumanBakedEye = true;
      tex.flipY = false;
      tex.wrapS = src.wrapS; tex.wrapT = src.wrapT;
      tex.channel = src.channel || 0;
      if (src.repeat && tex.repeat && typeof tex.repeat.copy === "function") { tex.repeat.copy(src.repeat); tex.offset.copy(src.offset); }
      // readTexturePixels returns rows top-down; a flipY source is sampled bottom-up, so flip the UV instead.
      if (src.flipY && tex.repeat && typeof tex.repeat.set === "function") { tex.repeat.y = -src.repeat.y; tex.offset.y = 1 - src.offset.y; }
      tex.generateMipmaps = true;
      tex.minFilter = THREE.LinearMipmapLinearFilter;
      tex.magFilter = THREE.LinearFilter;
      tex.anisotropy = 4;
      if (typeof THREE.SRGBColorSpace !== "undefined") tex.colorSpace = THREE.SRGBColorSpace;
      tex.needsUpdate = true;
      mat.map = tex;
      u.uHumanEyeBaked.value = 1;
      bakedEyes.push({ mat: mat, src: src, tex: tex, flag: u.uHumanEyeBaked });
      stats.eyesBaked += 1;
    }

    function apply(mat, kind) {
      if (disposed || !mat) return false;
      const k = kind || classifyHumanMaterial(mat);
      if (!k) return false;
      const fresh = installHumanShader(mat, k, { groom: k === "hair" && isGroomMaterial(mat) });
      const u = getHumanUniforms(mat);
      if (!u) return false;
      if (k === "skin" || k === "eye") {
        const lazy = lazyStore.get(mat);
        if (lazy) { lazy.pendingRig = rigApi; pendingEyes.push(lazy); }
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
      for (let i = 0; i < pendingEyes.length; i++) {
        if (pendingEyes[i].pendingRig === rigApi) pendingEyes[i].pendingRig = null;
      }
      pendingEyes.length = 0;
      for (let i = 0; i < bakedEyes.length; i++) {
        const b = bakedEyes[i];
        if (b.mat.map === b.tex) { b.mat.map = b.src; b.flag.value = 0; }
        b.tex.dispose();
      }
      bakedEyes.length = 0;
      if (lut) lut.dispose();
      lut = null;
    }

    return {
      classify: function (mat) {
        const k = classifyHumanMaterial(mat);
        if (!k && mat && RE_CREW_CLOTH.test(mat.name || "")) installCrewClothDawnLift(mat);
        return k;
      },
      apply: apply,
      getLutTexture: function () { return lut; },
      getStatus: function () { return { skin: stats.skin, hair: stats.hair, eye: stats.eye, eyesBaked: stats.eyesBaked, lutBuilt: !!lut, disposed: disposed }; },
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
    detectIrises: detectIrises,
    detectStrandAxis: detectStrandAxis,
    bakeEyePixels: bakeEyePixels,
    setDetail: setDetail,
    setSkinCtMap: setSkinCtMap,
    loadSkinCtMaps: loadSkinCtMaps,
    patchHumanShader: patchHumanShader,
    patchCrewClothDawnShader: patchCrewClothDawnShader,
    installCrewClothDawnLift: installCrewClothDawnLift,
    installHumanShader: installHumanShader,
    getHumanUniforms: getHumanUniforms,
    createHumanShaderRig: createHumanShaderRig
  };
});
