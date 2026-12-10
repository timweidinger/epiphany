#!/usr/bin/env node
/*
 * Renders the vector art in art.js to WebP files in tools/label_art/out/.
 *
 *   node tools/label_art/render_labels.mjs            # render everything
 *   node tools/label_art/render_labels.mjs dyno_dial  # render the named pieces only
 *
 * Needs Playwright and a Chromium binary. Override the defaults with PLAYWRIGHT_PATH and
 * CHROMIUM_PATH. Fonts are loaded from tools/label_art/fonts/ so output does not depend on the
 * fonts installed on the machine. Run tools/blender/garage.py afterward to rebuild assets/garage.glb.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(HERE, "out");
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");

const FONTS = [
  ["Heros", 400, "texgyreheros-regular.otf"],
  ["Heros", 700, "texgyreheros-bold.otf"],
  ["HerosCn", 400, "texgyreheroscn-regular.otf"],
  ["HerosCn", 700, "texgyreheroscn-bold.otf"],
];

function fontCss() {
  return FONTS.map(function (f) {
    const b64 = fs.readFileSync(path.join(HERE, "fonts", f[2])).toString("base64");
    return `@font-face { font-family: '${f[0]}'; font-weight: ${f[1]}; src: url(data:font/otf;base64,${b64}) format('opentype'); }`;
  }).join("\n");
}

const only = process.argv.slice(2);
fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium",
  headless: true,
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
try {
  const page = await browser.newPage();
  page.on("pageerror", function (e) { console.error("[page error]", e.message); process.exitCode = 1; });
  await page.setContent(`<!doctype html><html><head><style>${fontCss()}</style></head><body></body></html>`);
  await page.addScriptTag({ content: fs.readFileSync(path.join(HERE, "art.js"), "utf8") });
  await page.evaluate(async function () {
    await Promise.all(["400 20px Heros", "700 20px Heros", "400 20px HerosCn", "700 20px HerosCn"].map(function (f) { return document.fonts.load(f); }));
  });
  const names = await page.evaluate(function () { return Object.keys(window.EPIPHANY_LABEL_ART.ART); });
  let total = 0;
  for (const name of names) {
    if (only.length && !only.includes(name)) continue;
    const dataUrl = await page.evaluate(async function (n) {
      const a = window.EPIPHANY_LABEL_ART.ART[n];
      const c = document.createElement("canvas");
      c.width = a.w;
      c.height = a.h;
      const ctx = c.getContext("2d");
      ctx.imageSmoothingQuality = "high";
      a.draw(ctx, a.w, a.h);
      // Chromium writes lossless WebP at quality 1.
      return c.toDataURL("image/webp", a.lossless ? 1.0 : (a.quality || 0.9));
    }, name);
    const buf = Buffer.from(dataUrl.split(",")[1], "base64");
    fs.writeFileSync(path.join(OUT, name + ".webp"), buf);
    total += buf.length;
    console.log(`${name}.webp  ${(buf.length / 1024).toFixed(1)} KiB`);
  }
  console.log(`total ${(total / 1024).toFixed(1)} KiB`);
} finally {
  await browser.close();
}
