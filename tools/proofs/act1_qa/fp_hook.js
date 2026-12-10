// Init script: keeps the garage controller handle as window.__qaFP so tests can read the player's pose.
(() => { let api; Object.defineProperty(window, "EPIPHANY_FP", { configurable: true, get() { return api; }, set(v) { api = v; const orig = v.createGarageControls; if (orig) v.createGarageControls = function (...a) { const c = orig.apply(this, a); window.__qaFP = c; return c; }; } }); })();
