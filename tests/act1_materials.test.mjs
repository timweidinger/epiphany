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
