// One still per station camera (dyno, workbench...) in the live game, for depth-of-field checks.
// Usage: PLAYWRIGHT_PATH=... node tools/proofs/station_shot.mjs URL OUTPREFIX [mode,mode...]
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH || "playwright");
const [url, out, modes] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const page = await (await browser.newContext({ viewport: { width: 1280, height: 854 } })).newPage();
await page.addInitScript(() => localStorage.clear());
await page.goto(url, { timeout: 120000 });
// Headless Chromium stops sending animation frames to an idle page, so waits force frames with screenshots.
const until = async (fn, ms) => { const end = Date.now() + ms; while (Date.now() < end) { await page.screenshot({ timeout: 90000 }); if (await page.evaluate(fn)) return true; } return false; };
await until(() => !!window.__EPIPHANY__, 60000);
await page.click("#btnStart");
await until(() => window.__EPIPHANY__.isGarageReady(), 180000);
await page.addStyleTag({ content: "#hud, #subtitleBar, #pathTraceBadge, #ptHud, #interactPrompt, .epiHint { display: none !important; }" });
for (const mode of (modes || "dyno").split(",")) {
  await page.evaluate((m) => window.__EPIPHANY__.setCameraMode(m), mode);
  for (let i = 0; i < 60; i++) await page.screenshot({ timeout: 90000 });
  await page.screenshot({ path: `${out}_${mode}.png`, timeout: 90000 });
  console.log(mode, JSON.stringify(await page.evaluate(() => { const s = window.__epiphanyLookdev || {}; return { focus: s.focusDistance, aperture: s.apertureRange, autoFocus: s.autoFocus, closeFocusBlur: s.closeFocusBlur }; })));
}
await browser.close();
