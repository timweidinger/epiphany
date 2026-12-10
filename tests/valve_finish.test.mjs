import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const F = require("../valve_finish.js");

class Color { constructor() { this.r = this.g = this.b = 1; } setRGB(r, g, b) { Object.assign(this, { r, g, b }); return this; } }
class Vec2 { constructor() { this.x = this.y = 1; } set(x, y) { Object.assign(this, { x, y }); } }
class DataTexture { constructor(px, w, h) { Object.assign(this, { px, w, h }); } }
class MeshStandardMaterial {
  constructor(p) { this.isMeshStandardMaterial = true; this.color = new Color(); this.normalScale = new Vec2(); this.userData = {}; Object.assign(this, p); }
  copy(src) { Object.assign(this, src, { color: this.color, normalScale: this.normalScale }); return this; }
}
class MeshPhysicalMaterial extends MeshStandardMaterial { constructor(p) { super(p); this.isMeshPhysicalMaterial = true; this.anisotropy = 0; } }
const THREE = { MeshStandardMaterial, MeshPhysicalMaterial, DataTexture, RGBAFormat: 0, UnsignedByteType: 0, RepeatWrapping: 0, LinearMipmapLinearFilter: 0, LinearFilter: 0, SRGBColorSpace: "srgb" };

test("valve metals get measured reflectance, fine turned grooves and an opt-out from the PBR rig", () => {
  const brass = F.apply(THREE, new MeshStandardMaterial({ name: "Mat_C36000_Brass", metalness: 1 }));
  assert.ok(brass.isMeshPhysicalMaterial);
  assert.ok(Math.abs(brass.color.r * 0.985 - 0.91) < 1e-6 && Math.abs(brass.color.b * 0.985 - 0.42) < 1e-6);
  assert.equal(brass.userData.photoPbr, true);
  assert.equal(brass.anisotropy, 0, "raster anisotropy made the parts glow under the bench lamp");
  const n = brass.normalMap, rowTilt = (y) => n.px[(y * n.w) * 4 + 1];
  for (let y = 0; y < 16; y++) assert.equal(Math.sign(rowTilt(y) - 128), Math.sign(rowTilt(y + 4) - 128), "grooves repeat every 4 px");
  const bronze = F.apply(THREE, new MeshPhysicalMaterial({ name: "Mat_SAE841_Bronze" }));
  assert.notEqual(bronze.normalMap, brass.normalMap, "sintered bronze is porous, not turned");
  assert.ok(bronze.roughness > brass.roughness);
});

test("materials without a known finish are left untouched", () => {
  const rubber = new MeshStandardMaterial({ name: "Mat_EPDM_Elastomer" });
  assert.equal(F.apply(THREE, rubber), rubber);
  assert.equal(rubber.userData.photoPbr, undefined);
});

test("the hard-anodized housing is a dark satin dielectric while other parts of the same alloy stay bare metal", () => {
  const housing = F.apply(THREE, new MeshStandardMaterial({ name: "Mat_CNC_6061_Aluminum", metalness: 1 }), "part_01_1");
  assert.equal(housing.metalness, 0);
  assert.ok(housing.color.r * 0.985 < 0.06, "anodized oxide is near black");
  assert.ok(housing.roughness >= 0.5, "satin, not polished");
  const cap = F.apply(THREE, new MeshStandardMaterial({ name: "Mat_CNC_6061_Aluminum", metalness: 1 }), "part_16");
  assert.equal(cap.metalness, 1);
  const insert = F.apply(THREE, new MeshStandardMaterial({ name: "Mat_Spring_Steel", metalness: 1 }), "part_01_2");
  assert.equal(insert.metalness, 1, "only the housing's aluminum is anodized");
});
