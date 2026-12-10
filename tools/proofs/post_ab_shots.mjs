// A/B stills of the raster post chain for edge and lens checks. Usage:
// PLAYWRIGHT_PATH=... node tools/proofs/post_ab_shots.mjs URL OUTDIR
// For each view, saves one frame per variant: as built, CAS off, SSR off, bloom off, and everything off but
// MSAA/TAA/SMAA (ONLY_BUILT=1 keeps just the first). Variants change one setting through __EPIPHANY__.perf and restore it afterward.
import { createRequire } from "node:module";
import fs from "node:fs";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH || "playwright");
const [url, out] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const page = await (await browser.newContext({ viewport: { width: 1280, height: 854 } })).newPage();
await page.addInitScript(() => localStorage.clear());
await page.goto(url, { timeout: 120000 });
const until = async (fn, ms) => { const end = Date.now() + ms; while (Date.now() < end) { await page.screenshot({ timeout: 90000 }); if (await page.evaluate(fn)) return true; } return false; };
await until(() => !!window.__EPIPHANY__, 60000);
await page.click("#btnStart");
await until(() => window.__EPIPHANY__.isGarageReady(), 180000);
await page.addStyleTag({ content: "#hud, #subtitleBar, #pathTraceBadge, #ptHud, #interactPrompt, .epiHint { display: none !important; }" });
const views = JSON.parse(process.env.VIEWS || JSON.stringify({
  bench: [-0.05, 1.22, -1.98, -0.05, 0.92, -2.42],
  pegboard: [0.3, 1.45, -1.6, 0.1, 1.45, -2.9],
  wide: [1.2, 1.6, 1.0, -0.4, 1.0, -2.4]
}));
const variants = process.env.ONLY_BUILT ? { built: [{}, {}] } : {
  built: [{}, {}],
  cas_off: [{ aa: { casStrength: 0 } }, { aa: { casStrength: 0.24 } }],
  ssr_off: [{ passes: { ssr: false } }, { passes: { ssr: true } }],
  bloom_off: [{ passes: { bloom: false } }, { passes: { bloom: true } }]
};
const apply = (v) => page.evaluate((v) => { const p = window.__EPIPHANY__.perf; if (v.aa) p.setAa(v.aa); if (v.passes) p.setPostPasses(v.passes); if (v.grade) p.setGrade(v.grade); }, v);
const settle = async () => { for (let i = 0; i < 40; i++) await page.screenshot({ timeout: 90000 }); };
for (const [name, v] of Object.entries(views)) {
  await page.evaluate((v) => { window.__EPIPHANY__.setCameraMode("workbench"); window.__EPIPHANY__.setCustomCamera(...v); }, v);
  for (const [vn, [on, off]] of Object.entries(variants)) {
    await apply(on);
    await settle();
    await page.screenshot({ path: `${out}/${name}_${vn}.png`, timeout: 120000 });
    await apply(off);
  }
}
await browser.close();
