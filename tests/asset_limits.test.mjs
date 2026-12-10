import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const LIMIT = 25 * 1024 * 1024; // Cloudflare Workers Static Assets: 25 MiB per file, no limit on the total

function walk(dir, out = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p, out);
    else out.push(p);
  }
  return out;
}

test("no single file in assets/ or dist/ exceeds Cloudflare's 25 MiB per-file limit", () => {
  for (const d of ["assets", "dist"]) {
    const dir = path.join(root, d);
    if (!fs.existsSync(dir)) continue;
    for (const f of walk(dir)) {
      const size = fs.statSync(f).size;
      assert.ok(size <= LIMIT, `${path.relative(root, f)} is ${(size / 1048576).toFixed(2)} MiB, over the 25 MiB per-file limit`);
    }
  }
});
