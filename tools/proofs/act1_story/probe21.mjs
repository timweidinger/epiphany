// Loads the game with the discovery and prologue switches and reports why the Act 1 runtime is not up.
import { createRequire } from "module";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/node_modules/");
const { chromium } = require("playwright");
const b = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox"] });
const p = await b.newPage();
const errs = []; p.on("pageerror", (e) => errs.push("ERR " + e)); p.on("console", (m) => { if (m.type() === "error" || /garage|act1|prologue/i.test(m.text())) errs.push(m.type() + " " + m.text().slice(0, 200)); });
await p.addInitScript(() => { localStorage.setItem("epiphany_dev_discovery", "1"); localStorage.setItem("epiphany_dev_prologue", "1"); });
await p.goto("http://localhost:" + (process.env.EPI_PORT || 8931) + "/index.html");
await p.waitForTimeout(90000);
console.log(JSON.stringify(await p.evaluate(() => ({ rt: !!(window.EPIPHANY_ACT1 && window.EPIPHANY_ACT1.rt), act1: !!window.EPIPHANY_ACT1, enabled: window.EPIPHANY_ACT1 && window.EPIPHANY_ACT1.enabled() }))));
console.log(errs.slice(0, 15).join("\n"));
await b.close();
