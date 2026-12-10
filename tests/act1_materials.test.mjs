import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const A = require("../act1_materials.js");

class MeshPhysicalMaterial { constructor(p) { Object.assign(this, p); } }
const THREE = { MeshPhysicalMaterial, Color: class { constructor(h) { this.hex = h; } }, FrontSide: 0, CustomBlending: 5, OneFactor: 201, OneMinusSrcAlphaFactor: 205 };

test("coolant is a transmissive liquid the path tracer can render, and its glass never adds a second transmission layer", () => {
  const coolant = A.createCoolantMaterial(THREE, { name: "Mat_Dyno_Fluid", thickness: 0.05 });
  assert.equal(coolant.name, "Mat_Dyno_Fluid", "keeps the source name other code keys on");
  assert.equal(coolant.transmission, 1.0);
  assert.equal(coolant.thickness, 0.05);
  assert.equal(coolant.attenuationColor.hex, A.COOLANT.attenuationColor);
  assert.equal(coolant.onBeforeCompile, undefined, "standard properties only, so path tracing matches");

  const glass = A.createThinGlassMaterial(THREE, { name: "Mat_Borosilicate_Glass" });
  assert.ok(!glass.transmission, "three.js cannot show one transmissive object through another");
  assert.equal(glass.transparent, true);
  const shader = { fragmentShader: "#include <opaque_fragment>" };
  glass.onBeforeCompile(shader);
  assert.match(shader.fragmentShader, /gl_FragColor\.a=/);
});

test("UV dye materials share one flashlight state and default to an irregular dried-stain patch", () => {
  class Vector3 { constructor(x = 0, y = 0, z = 0) { Object.assign(this, { x, y, z }); } copy(v) { Object.assign(this, { x: v.x, y: v.y, z: v.z }); return this; } }
  class DataTexture { constructor(data) { this.image = { data }; } dispose() { this.disposed = true; } }
  class ShaderMaterial { constructor(p) { Object.assign(this, p); this.userData = {}; } }
  const T = { Vector3, DataTexture, ShaderMaterial, RGBAFormat: 0, UnsignedByteType: 0, LinearMipmapLinearFilter: 0, LinearFilter: 0, AdditiveBlending: 2, DoubleSide: 2 };
  const uv = A.createUvDye(T);
  const a = uv.material(), b = uv.material({ gain: 1.6 });
  uv.setLight({ on: 1, dark: 1, position: new Vector3(1, 2, 3), direction: new Vector3(0, -1, 0) });
  assert.equal(a.uniforms.uOn.value, 1);
  assert.equal(b.uniforms.uPos.value.y, 2, "every dye material sees the same flashlight");
  assert.equal(b.uniforms.uGain.value, 1.6);
  const alpha = a.uniforms.uMap.value.image.data.filter((_, i) => i % 4 === 3);
  assert.ok(alpha.some((v) => v > 200) && alpha.some((v) => v === 0), "the patch has a bright rim and a clean outside");
  uv.dispose();
  assert.equal(a.uniforms.uMap.value.disposed, true);
});

test("wet stain is glossy only where liquid still stands on top, and matte where it soaked in", () => {
  const m = A.createWetStainMaterial(THREE, { map: { name: "stain" } });
  assert.equal(m.name, "act1_stain");
  assert.ok(m.roughness > 0.7, "soaked cardboard stays matte");
  const shader = { fragmentShader: "#include <roughnessmap_fragment>\n#include <lights_physical_fragment>" };
  m.onBeforeCompile(shader);
  assert.match(shader.fragmentShader, /act1Pool = smoothstep\(0\.6, 0\.9, diffuseColor\.a\)/);
  assert.ok(shader.fragmentShader.indexOf("material.clearcoat *= act1Pool") > shader.fragmentShader.indexOf("#include <lights_physical_fragment>"), "the clear coat is gated after three sets it");
});
