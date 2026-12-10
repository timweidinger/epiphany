import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const require = createRequire(import.meta.url);
const FSIM = require(path.join(ROOT, "factory_sim.js"));

const factory3dJs = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");
const blenderPy = fs.readFileSync(path.join(ROOT, "tools/blender/factory_machines.py"), "utf8");

function getDirSizeBytes(dirPath) {
  let total = 0;
  for (const entry of fs.readdirSync(dirPath, { withFileTypes: true })) {
    const full = path.join(dirPath, entry.name);
    if (entry.isDirectory()) total += getDirSizeBytes(full);
    else total += fs.statSync(full).size;
  }
  return total;
}

function pointToSegmentDist(px, pz, ax, az, bx, bz) {
  const dx = bx - ax;
  const dz = bz - az;
  const lenSq = dx * dx + dz * dz;
  if (lenSq < 1e-9) return Math.hypot(px - ax, pz - az);
  const t = Math.max(0, Math.min(1, ((px - ax) * dx + (pz - az) * dz) / lenSq));
  return Math.hypot(px - (ax + t * dx), pz - (az + t * dz));
}

function boxToSegmentClearance(box, ax, az, bx, bz, agvHalfW) {
  // Sample dense points along the AGV segment and compute minimum signed AABB clearance
  const segLen = Math.hypot(bx - ax, bz - az);
  const steps = Math.max(8, Math.ceil(segLen / 0.15));
  let minClear = Infinity;
  for (let s = 0; s <= steps; s++) {
    const t = s / steps;
    const x = ax + (bx - ax) * t;
    const z = az + (bz - az) * t;
    const dx = Math.max(box.minX - x, 0, x - box.maxX);
    const dz = Math.max(box.minZ - z, 0, z - box.maxZ);
    const d = Math.hypot(dx, dz) - agvHalfW;
    if (d < minClear) minClear = d;
  }
  return minClear;
}

function boxToBoxClearance(a, b) {
  const dx = Math.max(a.minX - b.maxX, b.minX - a.maxX, 0);
  const dz = Math.max(a.minZ - b.maxZ, b.minZ - a.maxZ, 0);
  return Math.hypot(dx, dz);
}

test("assets/factory_machines.glb exports 4 distinct kraft carton variants, stainless patina, CNC swarf/window glaze, circular gauge glass & frosted dock lites <= 3.5 MB", () => {
  const glbPath = path.join(ROOT, "assets", "factory_machines.glb");
  assert.ok(fs.existsSync(glbPath), "assets/factory_machines.glb must exist");
  const buf = fs.readFileSync(glbPath);
  const sizeMb = buf.length / (1024 * 1024);
  assert.ok(sizeMb <= 3.5, `factory_machines.glb (${sizeMb.toFixed(2)} MB) must stay <= 3.5 MB`);

  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));
  assert.ok((gltf.extensionsUsed || []).includes("KHR_draco_mesh_compression"), "GLB must use Draco compression");

  const matNames = new Set((gltf.materials || []).map((m) => m.name));
  const requiredMats = [
    "mat_carton_a",
    "mat_carton_b",
    "mat_carton_c",
    "mat_carton_d",
    "mat_stainless_patina",
    "mat_glass_cnc_window",
    "mat_glass_screen",
    "mat_glass_gauge",
    "mat_cnc_swarf",
    "mat_glass_dock_frosted",
    "mat_safety_yellow_scuffed"
  ];
  for (const mName of requiredMats) {
    assert.ok(matNames.has(mName), `factory_machines.glb missing upgraded PBR material: ${mName}`);
  }
});

test("factory_3d.js enforces strict CNC spark chamber containment, tungsten additive streak shader, 12-sided counterbored manifolds & beveled LED fixtures", () => {
  // Strict CNC chamber containment arrays & zero robot arc-welding sparks
  assert.ok(factory3dJs.includes("sparkMinX"), "factory_3d.js must clamp sparks with sparkMinX/sparkMaxX bounds");
  assert.ok(factory3dJs.includes("sparkMaxZ"), "factory_3d.js must clamp sparks strictly behind CNC polycarbonate glass");
  assert.ok(factory3dJs.includes("cncWorkLights"), "factory_3d.js must pulse warm interior CNC work-light bounce during cuts");
  assert.equal(factory3dJs.includes('kind: "robot"'), false, "6-axis assembly robots must NOT emit stray floating yellow sparks");

  // Additive optical-blurred hot tungsten spark ShaderMaterial
  assert.ok(factory3dJs.includes("AdditiveBlending"), "sparkMat must use AdditiveBlending");
  assert.ok(factory3dJs.includes("vec3 hotCore"), "sparkMat must render white-hot tungsten core fading into amber tail");

  // Smooth 12-sided counterbored manifolds with anisotropic face-mill toolpath normal/roughness maps
  assert.ok(factory3dJs.includes("manifoldNormalTex"), "partStage materials must bind anisotropic CNC face-mill normalMap");
  assert.ok(factory3dJs.includes("manifoldRoughTex"), "partStage materials must bind CNC face-mill roughnessMap");
  assert.ok(factory3dJs.includes("seg: 12, rx: Math.PI / 2"), "Manifold ports must use smooth 12-sided circular bores (no coarse hexagons)");

  // Beveled finned aluminum high-bay LED fixtures & varied fallback carton suite
  assert.ok(factory3dJs.includes("highBayHousing"), "factory_3d.js must render beveled finned aluminum high-bay LED fixtures");
  assert.ok(factory3dJs.includes("dockLampHousing"), "factory_3d.js must frame dock bay lamps in beveled aluminum housings");
  assert.ok(factory3dJs.includes("ledLensTex"), "MAT.ledFixture must use prismatic polycarbonate diffuser lens texture");
  assert.ok(factory3dJs.includes("cartonVariants"), "factory_3d.js must provide 4 varied kraft carton fallback materials");
});

test("Shipping bay staging props maintain >= 0.25m clearance from AGV corridors and each other on both Starter Shop and Stage 5 Mega-Line", () => {
  const cases = [
    { name: "Starter Stage 2", f: FSIM.createStarterFactory(2) },
    { name: "Mega-Line Stage 5", f: FSIM.createMegaLineFactory() }
  ];

  for (const tc of cases) {
    const f = tc.f;
    FSIM.rebuildAgvFleet(f);
    const W = f.width;
    const H = f.height;
    const dockCount = H >= 18 ? 3 : 2;
    const dockPositions = [];
    for (let d = 0; d < dockCount; d++) dockPositions.push(((d + 1) / (dockCount + 1)) * H);
    const allAisleRows = FSIM.findOpenAisleRows(f);
    const minAisleZ = allAisleRows.length > 0 ? Math.min(...allAisleRows) : 1.85;

    // Exact East & perimeter staging footprints mirroring buildEnvironment() in factory_3d.js
    const props = [];
    const addBox = (label, cx, cz, halfX, halfZ) => {
      props.push({ label, minX: cx - halfX, maxX: cx + halfX, minZ: cz - halfZ, maxZ: cz + halfZ });
    };

    if (H >= 18 && dockPositions.length >= 3) {
      const bayGapZ = (dockPositions[1] + dockPositions[2]) * 0.5;
      addBox("east_tool", W + 1.48, Math.max(1.2, dockPositions[0] - 2.65), 0.26, 0.76);
      addBox("east_cage", W + 1.34, bayGapZ - 0.72, 0.42, 0.54);
      addBox("east_pallet", W - 0.05, bayGapZ - 0.25, 0.43, 0.58);
      addBox("east_jack", W + 1.12, bayGapZ + 1.12, 0.60, 0.30);
    } else {
      addBox("ne_tool", W - 2.45, -1.32, 0.76, 0.26);
      addBox("ne_pallet", W - 0.15, -0.92, 0.58, 0.43);
      addBox("ne_cage", W + 1.34, -0.52, 0.42, 0.54);
      addBox("se_cage", W + 1.34, H + 0.45, 0.42, 0.54);
      addBox("se_pallet", W - 0.15, H + 0.82, 0.58, 0.43);
      addBox("se_jack", W - 2.25, H + 0.86, 0.65, 0.30);
    }
    if (minAisleZ >= 0.45) {
      addBox("n_pallet", W * 0.22, -1.28, 0.58, 0.43);
      addBox("n_cage", W * 0.36, -1.32, 0.54, 0.42);
      addBox("n_tool", W * 0.52, -1.38, 0.76, 0.26);
    } else {
      addBox("n_tool", W * 0.46, -1.62, 0.76, 0.26);
    }
    addBox("s_pallet", W * 0.24, H + 1.24, 0.58, 0.43);
    addBox("s_cage", W * 0.42, H + 1.26, 0.54, 0.42);
    addBox("s_jack", W * 0.58, H + 1.24, 0.65, 0.30);
    addBox("w_pallet", -1.38, H * 0.28, 0.43, 0.58);
    addBox("w_cage", -1.38, H * 0.72, 0.42, 0.54);

    // 1. Pairwise prop-to-prop separation >= 0.25m
    for (let i = 0; i < props.length; i++) {
      for (let j = i + 1; j < props.length; j++) {
        const gap = boxToBoxClearance(props[i], props[j]);
        assert.ok(
          gap >= 0.25,
          `${tc.name}: prop overlap between ${props[i].label} and ${props[j].label} (gap=${gap.toFixed(3)}m < 0.25m)`
        );
      }
    }

    // 2. Prop-to-AGV-loop clearance >= 0.25m across every AGV waypoint segment
    const agvHalfW = 0.40;
    for (const a of f.agvs) {
      const wps = a.waypoints;
      for (let w = 0; w < wps.length; w++) {
        const p0 = wps[w];
        const p1 = wps[(w + 1) % wps.length];
        for (const pr of props) {
          const clear = boxToSegmentClearance(pr, p0.x, p0.z, p1.x, p1.z, agvHalfW);
          assert.ok(
            clear >= 0.25,
            `${tc.name}: ${a.id} clips ${pr.label} on seg (${p0.x.toFixed(2)},${p0.z.toFixed(2)})->(${p1.x.toFixed(2)},${p1.z.toFixed(2)}), clearance=${clear.toFixed(3)}m`
          );
        }
      }
    }
  }
});

test("Strict hygiene and dist <= 24 MiB budget hold across Turing R2 factory updates", () => {
  const selfSrc = fs.readFileSync(path.join(ROOT, "tests/factory_turing_r2.test.mjs"), "utf8");
  for (const [name, src] of [
    ["factory_3d.js", factory3dJs],
    ["tools/blender/factory_machines.py", blenderPy],
    ["tests/factory_turing_r2.test.mjs", selfSrc]
  ]) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
    assert.equal(/border-left\s*:/i.test(src), false, `${name} must contain ZERO border-left stripes`);
  }
  const distDir = path.join(ROOT, "dist");
  assert.ok(fs.existsSync(distDir), "dist/ must be built");
  const distMiB = getDirSizeBytes(distDir) / (1024 * 1024);
  assert.ok(distMiB <= 24.0, `dist/ (${distMiB.toFixed(2)} MiB) must stay <= 24.0 MiB`);
});
