# Act 1 discovery proof scripts

Headless Chromium drivers for the discovery story (developer switch `localStorage.epiphany_dev_discovery = "1"`, which lib.mjs sets), used for the stage reviews.

1. Build and serve: `bash build.sh`, then `python3 -m http.server 8931 --bind 127.0.0.1 --directory dist`.
2. Run a script with an output folder: `node run2.mjs <outDir>` (stages 1 and 2 end to end, numbered frames, then `done:`, `voice:`, `clock`, `fps` and `errs:` lines).

- `lib.mjs`: opens the game, and exposes `fp(x, z, lookX, lookY, lookZ)`, `cam`, `dbg(fn, ...args)` (the runtime's `debug` object), `idle` and `shot`. It loads Playwright from `/home/tim/projects/nearest-neighbors-models/node_modules/` and Chromium from `/run/current-system/sw/bin/chromium`.
- `run2.mjs`: the full stage 1 and 2 run. Under heavy machine load it takes about 45 minutes.
- `probe14.mjs`: the bore at several turns (`debug.inspect`, `boreTurn`).
- `probe15.mjs`: the stage 2 review fixes without replaying the story: the held stub, the manual, the pan, the hacksaw and the cut face.
- `probe16.mjs`: close looks at the hacksaw.
- `prologue_run.mjs`: the layoff prologue end to end on the stand-in rooms, with the developer switch (`localStorage.epiphany_dev_prologue = "1"`) set before load. It ends in the garage and prints the game phase, the voice log and the clock.

Headless Chromium stops drawing frames when the page is idle; the scripts wait on animation frames or force them with screenshots.
