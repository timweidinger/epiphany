import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const stage2Src = fs.readFileSync(path.join(ROOT, "act1_stage2.js"), "utf8");
const discoverySrc = fs.readFileSync(path.join(ROOT, "act1_discovery.js"), "utf8");

test("Stage 2 keeps the laser-scanned cast-iron bench_vise visible and removes blue primitive vise boxes", () => {
  assert.doesNotMatch(stage2Src, /glbVise\.visible\s*=\s*false/, "must not hide bench_vise GLB");
  assert.match(stage2Src, /glbVise\.visible\s*=\s*true/, "keeps bench_vise GLB visible");
  assert.doesNotMatch(stage2Src, /0x3b4a58/, "no blue-gray primitive vise material");
  assert.match(stage2Src, /beveledPlate\(/, "uses beveled soft-jaw clamping inserts");
});

test("Shop rag uses thick subdivided cloth geometry clear of the dyno rig and seats the spring on top", () => {
  assert.match(stage2Src, /new THREE\.BoxGeometry\(RAG_W,\s*RAG_THICK,\s*RAG_D,\s*24,\s*2,\s*24\)/, "rag is a thick subdivided cloth mesh");
  assert.match(stage2Src, /function ragWorldPoint\(/, "parts seat using exact rag top surface height");
  assert.match(stage2Src, /inspectable\("spring"[\s\S]*0\.0144/, "spring rest clears coil radius 0.014 m above rag");
  assert.match(stage2Src, /Mat_Caliper_LCD/, "digital caliper continuity controls Mat_Caliper_LCD");
  assert.match(stage2Src, /drawSeg7\(g,\s*" 0\.00"/, "caliper reads 0.00 before measurement");
});

test("Coolant drain stream uses translucent olive-amber liquid and centered pan alignment without glaring white ripples", () => {
  assert.match(stage2Src, /Q\.panUnder\[0\]\s*=\s*Q\.cock\[0\]/, "panUnder aligns to drain cock X");
  assert.match(stage2Src, /Q\.panUnder\[2\]\s*=\s*Q\.cock\[2\]/, "panUnder aligns to drain cock Z");
  assert.match(stage2Src, /act1_drain_stream/, "custom translucent coolant stream material");
  assert.doesNotMatch(stage2Src, /0xd8efe0/, "no glaring white ripple disc material");
});

test("Key fob uses molded rounded housing with cut nickel key blade and thermometer dial avoids washout", () => {
  assert.match(discoverySrc, /fobShape\.holes\.push\(fobHole\)/, "key fob has molded eyelet hole");
  assert.match(discoverySrc, /bladeShape\.lineTo\(0\.0018/, "ignition key blade has automotive bitting cuts");
  assert.doesNotMatch(discoverySrc, /#f4f2ea/, "thermometer dial no longer uses near-white blooming albedo");
  assert.match(discoverySrc, /BIMETAL\s+STAINLESS/, "thermometer dial carries high-contrast scale markings");
  assert.doesNotMatch(stage2Src, /\u2014/, "zero em dashes in act1_stage2.js");
  assert.doesNotMatch(discoverySrc, /\u2014/, "zero em dashes in act1_discovery.js");
});
