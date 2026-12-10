// Writes tools/audio/interview_scripts/<character_id>.json from interviews_data/*.json, for the voice recording.
// Usage: node tools/interviews/export_voice_scripts.mjs
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const IV = require(path.join(repo, "interviews.js"));
const dataDir = path.join(repo, "interviews_data");
const outDir = path.join(repo, "tools", "audio", "interview_scripts");
fs.mkdirSync(outDir, { recursive: true });

let failed = false;
for (const file of fs.readdirSync(dataDir).filter((f) => f.endsWith(".json")).sort()) {
  const data = JSON.parse(fs.readFileSync(path.join(dataDir, file), "utf8"));
  const errors = IV.validateCharacter(data);
  if (errors.length > 0) {
    failed = true;
    console.error(errors.join("\n"));
    continue;
  }
  const script = IV.buildVoiceScript(data);
  fs.writeFileSync(path.join(outDir, file), JSON.stringify(script, null, 2) + "\n");
  const chars = script.lines.reduce((sum, l) => sum + l.text.length, 0);
  console.log(`${script.character_id}: ${script.lines.length} lines, ${chars} characters`);
}
process.exit(failed ? 1 : 0);
