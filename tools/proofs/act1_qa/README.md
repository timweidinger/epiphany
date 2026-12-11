# Act 1 QA scripts

These are the re-test and blind photo test scripts behind `docs/epiphany/ACT1_PUNCHLIST.md` and the proofs in `docs/epiphany/proofs/act1_retest/`. Run every command from the repository root.

## Setup

1. Build: `bash build.sh`.
2. Serve the build on a port you have checked is free: `node tools/proofs/act1_qa/serve.mjs dist 8817`. The server sends Content-Length, which the loading bar needs.
3. Start a persistent headless Chromium with CDP on port 9347 (Vulkan ANGLE):
   `chromium --headless=new --remote-debugging-port=9347 --user-data-dir=<dir> --use-gl=angle --use-angle=vulkan --enable-features=Vulkan --ignore-gpu-blocklist --no-sandbox --disable-dev-shm-usage --autoplay-policy=no-user-gesture-required --window-size=1600,900 about:blank`
4. Set `PLAYWRIGHT_PATH` to a Playwright module folder, and `QA_OUT` to the folder for screenshots.

## Driver

`node tools/proofs/act1_qa/d.mjs <script.js>` or `d.mjs -e "<code>"` runs a script body against the open page. The body sees `page`, `ctx`, `browser`, `shot(name)`, `sleep`, `log` and the helpers in `H`. Its `page.click` first releases pointer lock, and it reaches the hidden station buttons (`#nav*`) directly, as a shortcut for walking up and pressing E.

`fp_hook.js` is an init script that exposes `window.__qaFP` (`getPose`, `setPose`). `setPose` accepts only standable floor, so any accepted pose is a spot a player can walk to. `instr.js` is an init script that records subtitle changes, audio starts and frame gaps in `window.__qa`.

## Blind photo test

1. Start a fresh game with `fp_hook.js` loaded.
2. Capture: `MODE=raster|pt SPP=384 OUTDIR=<dir> ONLY=garage,workbench,vise,engine,gauge node tools/proofs/act1_qa/d.mjs tools/proofs/act1_qa/turing/capture_reach.js`. The poses match the sedan layout (bf33569). Path-traced frames use 384 samples (about 4 minutes a frame under heavy load).
3. Pairs: `MODES=raster python3 -I tools/proofs/act1_qa/turing/prep_real.py <refs_dir> <game_raw_dir> <out_dir> <seed>`. The reference photos and their licenses are listed in `docs/epiphany/proofs/act1_retest/blind_real/README.md`.

## Other scripts

- `retest_logic.js`, `retest_controls.js`, `k01_probe.js`, `regress*.js`: playthrough re-tests of the logic, controls and assembly rows.
- `dyno_bleed_shots.js`: the gauge bleed-down after the dyno pass (L20).
- `n08_sleep_repro.js`: packing then sleeping at once (N08).
- `prologue_play.js`: the prologue end to end with real input (the PROLOGUE rows).
- `bench_retest.mjs`: the hands-on bench re-test (A01, A02, A03, A12, A14, T24): no buttons, a wrong pick, the idle line, and a build with one E press per step, with game time per step. Usage: `node tools/proofs/act1_qa/bench_retest.mjs dist <outDir> [port]`.
- `p2_*.js`, `t_load.js`, `fps.js`, `prof_hitch.js`: loading, audio, reload and frame-time probes. Frame times are only meaningful on a quiet machine.
- `sheet.py`: contact sheets (`python3 -I tools/proofs/act1_qa/sheet.py out.png <cols> <cell width> <images...>`).
