/* Epiphany shared HUD kit: layout regions, icon chips and buttons, tooltip engine, notification stack, idle fade. */
(function (root) {
  "use strict";

  // 24x24 stroke icons. Used as CSS masks on [data-ic] elements and inline in tooltips and toasts.
  const ICONS = {
    sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M12 2.5v2.5 M12 19v2.5 M2.5 12H5 M19 12h2.5 M5.3 5.3l1.8 1.8 M16.9 16.9l1.8 1.8 M5.3 18.7l1.8-1.8 M16.9 7.1l1.8-1.8",
    moon: "M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5z",
    cash: "M3 7h18v10H3z M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z M6 10v4 M18 10v4",
    factory: "M3 20V10l6 3.5V10l6 3.5V5h4v15z M7 16.5h2 M13 16.5h2",
    walk: "M12 3.5a2 2 0 1 0 0 4 2 2 0 0 0 0-4z M12 9v6 M8 12l4-3 4 3 M12 15l-3 5.5 M12 15l3 5.5",
    wrench: "M15.5 3.5a5 5 0 0 0-5 6.7L4 16.7V20h3.3l6.5-6.5a5 5 0 0 0 6.7-5l-3.2 3.2-3-1-1-3z",
    gauge: "M4 17a8 8 0 1 1 16 0 M12 17l4.5-6 M3 20.5h18",
    box: "M4 8l8-4 8 4v8.5l-8 4-8-4z M4 8l8 4 8-4 M12 12v8.5",
    phone: "M6 4h3.2l1.8 5-2.4 1.6a11 11 0 0 0 4.8 4.8L15 13l5 1.8V18a2 2 0 0 1-2 2A14.5 14.5 0 0 1 4 6a2 2 0 0 1 2-2z",
    bed: "M3 19V6 M3 15h18v4 M21 15v-2.5a3 3 0 0 0-3-3h-7V15 M6.8 10a1.6 1.6 0 1 0 0 3.2 1.6 1.6 0 0 0 0-3.2z",
    console: "M4 4h16v12.5H4z M9 20.5h6 M12 16.5v4 M8 13v-3 M12 13V7.5 M16 13v-2",
    crew: "M9 5a3 3 0 1 0 0 6 3 3 0 0 0 0-6z M3 20a6 6 0 0 1 12 0 M16.5 5.5a2.5 2.5 0 0 1 0 5 M17.5 14a5 5 0 0 1 3.5 6",
    save: "M5 4h11l3 3v13H5z M8.5 4v5h6.5V4 M8.5 20v-6h7v6",
    ray: "M12 2.5v4 M12 17.5v4 M2.5 12h4 M17.5 12h4 M12 8.5l3.5 3.5-3.5 3.5L8.5 12z",
    sound: "M4 10v4h3l5 4V6l-5 4z M16 9a4.2 4.2 0 0 1 0 6 M18.6 6.4a8 8 0 0 1 0 11.2",
    mute: "M4 10v4h3l5 4V6l-5 4z M16 9.5l5 5 M21 9.5l-5 5",
    keys: "M3 7h18v10H3z M7 10.5h.01 M11 10.5h.01 M15 10.5h.01 M7.5 14h9",
    menu: "M4 7h16 M4 12h16 M4 17h16",
    back: "M10 6l-6 6 6 6 M4 12h16",
    refresh: "M20 12a8 8 0 1 1-2.4-5.7 M20 4v5h-5",
    clock: "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16z M12 8v4.2l3 1.8",
    star: "M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8L3.5 9.7l5.9-.9z",
    target: "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16z M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
    bolt: "M13.5 3L5.5 13.5h6l-1 7.5 8-10.5h-6z",
    pie: "M12 3v9h9a9 9 0 1 1-9-9z M15 3.5A9 9 0 0 1 20.5 9H15z",
    bars: "M5 20V11 M12 20V4 M19 20v-6",
    thermo: "M10 14V5a2 2 0 0 1 4 0v9a4 4 0 1 1-4 0z M12 10v6",
    grid: "M4 4h16v16H4z M4 10h16 M10 4v16",
    ledger: "M6 3h9l4 4v14H6z M15 3v4h4 M9 12h6 M9 16h6",
    layers: "M12 4l9 5-9 5-9-5z M3 14l9 5 9-5",
    layer: "M12 6.5l9 5-9 5-9-5z",
    shield: "M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.500-7-10V6z M9 12l2 2 4-4",
    building: "M5 21V4h9v17 M14 9h5v12 M8 8h3 M8 12h3 M8 16h3 M3 21h18",
    cursor: "M6 3l12 9-5 1.200 3 6-2 1-3-6-4 4z",
    conveyor: "M4 14h16a2 2 0 0 1 0 4H4a2 2 0 0 1 0-4z M7 16h.01 M12 16h.01 M17 16h.01 M8 14V9h8v5",
    hopper: "M5 4h14l-4 8v7H9v-7z",
    mill: "M6 3.5h12v6.500H6z M12 10v5 M9 15h6l-3 5z",
    lathe: "M3 8h5v8H3z M8 12h8 M16 8.500v7l5-3.500z M3 20h18",
    drop: "M12 3c3 4.500 6 7.500 6 11a6 6 0 0 1-12 0c0-3.500 3-6.500 6-11z",
    nut: "M12 3l7.800 4.500v9L12 21l-7.800-4.500v-9z M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
    crates: "M4 13h7v7H4z M13 13h7v7h-7z M8.500 4h7v7h-7z",
    pallet: "M3 20h18 M5 20v-3 M19 20v-3 M12 20v-3 M6 7h12v10H6z M12 7v10",
    trash: "M5 7h14 M9 7V4h6v3 M7 7l1 13h8l1-13",
    rotate: "M20 12a8 8 0 1 1-2.400-5.700 M20 4v5h-5 M12 9v6 M9 12h6",
    close: "M6 6l12 12 M18 6L6 18",
    chevron: "M9 6l6 6-6 6"
  };

  function svg(name, cls) {
    const d = ICONS[name] || ICONS.target;
    return '<svg class="epiSvg' + (cls ? " " + cls : "") + '" viewBox="0 0 24 24" aria-hidden="true"><path d="' + d + '" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  }

  function maskUrl(name) {
    const s = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='" + ICONS[name] + "' fill='none' stroke='%23000' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'/></svg>";
    return 'url("data:image/svg+xml,' + s.replace(/</g, "%3C").replace(/>/g, "%3E").replace(/"/g, "'") + '")';
  }

  // Full-screen dialogs. While one is open the notification stack waits underneath it.
  const MODALS = "#factoryModal:not(.hidden), #act2Modal:not(.hidden), #oemModal:not(.hidden), #saveCareerDrawer:not(.hidden), #act1Ending:not(.hidden), .epiHud:not(.hidden) .epiNav.open";

  function esc(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  /* ---------- Pure helpers (unit tested in tests/hud_layout.test.mjs) ---------- */

  // Where a tooltip of size (tw, th) goes for a target rect, inside a (vw, vh) viewport. Never leaves the viewport.
  function placeTip(target, tw, th, vw, vh, cursor) {
    const pad = 8, gap = 10;
    const w = Math.min(tw, vw - pad * 2), h = Math.min(th, vh - pad * 2);
    const cx = cursor ? cursor.x : target.left + target.width / 2;
    const below = vh - target.bottom - pad, above = target.top - pad;
    const right = vw - target.right - pad, left = target.left - pad;
    let x, y, side;
    if (cursor) {
      side = "cursor";
      x = cursor.x + 14;
      y = cursor.y + 18;
      if (y + h > vh - pad) y = cursor.y - h - 12;
      if (x + w > vw - pad) x = cursor.x - w - 14;
    } else if (below >= h + gap) {
      side = "below"; x = cx - w / 2; y = target.bottom + gap;
    } else if (above >= h + gap) {
      side = "above"; x = cx - w / 2; y = target.top - h - gap;
    } else if (right >= w + gap) {
      side = "right"; x = target.right + gap; y = target.top + (target.height - h) / 2;
    } else if (left >= w + gap) {
      side = "left"; x = target.left - w - gap; y = target.top + (target.height - h) / 2;
    } else {
      side = "fit"; x = cx - w / 2; y = below >= above ? target.bottom + gap : target.top - h - gap;
    }
    x = Math.max(pad, Math.min(vw - w - pad, Math.round(x)));
    y = Math.max(pad, Math.min(vh - h - pad, Math.round(y)));
    return { x: x, y: y, w: w, h: h, side: side };
  }

  // One short objective line drawn from the world model (world_state.js getHudModel). The model owns the facts;
  // this only picks the short wording for model.objective.action. The full sentence goes to the tooltip.
  const OBJECTIVE_WORDS = {
    workbench: ["Assemble the valve", "workbench"],
    dyno: ["Test the valve on the dyno", "thermal dyno"],
    ship: ["Pack the prototype", "shipping box"],
    sleep: ["Sleep until morning", "house door"],
    phone: ["Answer the wall phone", "wall phone"],
    console: ["Sign the next contract", "factory console"],
    ending: ["Act 1 complete", "Act 1 summary"]
  };
  function objectiveLine(model) {
    const action = model.objective.action;
    // An action without fixed wording (the discovery story) shows the model's own sentence, cut to one line by CSS.
    const words = OBJECTIVE_WORDS[action] || [model.objective.text || "Explore the garage", ""];
    const p = model.progress;
    const shipping = action === "console" && p && model.deadlines.length > 0;
    return {
      text: shipping ? "Ship " + p.total + " valves" : words[0],
      where: words[1],
      count: p ? p.done + "/" + p.total : "",
      pct: p ? Math.round(100 * p.done / Math.max(1, p.total)) : 0,
      late: model.deadlines.some(function (d) { return d.status === "late" || d.status === "due_today"; })
    };
  }

  // Resolve overlaps between world-anchored labels. items: [{x, y, w, h}] with (x, y) the bottom-center anchor.
  // Returns [{left, top, visible}] in the same order; a label that cannot fit inside bounds is hidden.
  function declutterLabels(items, bounds) {
    const gap = 4;
    const order = items.map(function (it, i) { return i; }).sort(function (a, b) { return items[b].y - items[a].y; });
    const placed = [];
    const out = new Array(items.length);
    for (let k = 0; k < order.length; k++) {
      const i = order[k], it = items[i];
      let left = Math.round(it.x - it.w / 2), top = Math.round(it.y - it.h);
      let moved = true, guard = 0;
      while (moved && guard++ < 24) {
        moved = false;
        for (let j = 0; j < placed.length; j++) {
          const p = placed[j];
          if (left < p.left + p.w + gap && left + it.w + gap > p.left && top < p.top + p.h + gap && top + it.h + gap > p.top) {
            top = p.top - it.h - gap;
            moved = true;
          }
        }
      }
      const visible = left >= bounds.left && top >= bounds.top && left + it.w <= bounds.right && top + it.h <= bounds.bottom;
      out[i] = { left: left, top: top, visible: visible };
      if (visible) placed.push({ left: left, top: top, w: it.w, h: it.h });
    }
    return out;
  }

  const PURE = { ICON_NAMES: Object.keys(ICONS), placeTip: placeTip, objectiveLine: objectiveLine, declutterLabels: declutterLabels };
  if (typeof module !== "undefined" && module.exports) module.exports = PURE;
  if (typeof document === "undefined") return;

  /* ---------- Styles ---------- */
  // The nav as one menu button that opens a labeled sheet: used on compact screens and on roots marked .epiMenuOnly.
  function navSheetRules(scope) {
    return [
      scope + ".epiNavToggle { display: inline-flex; }",
      scope + ".epiNavSheet { display: none; }",
      scope + ".epiNav.open .epiNavSheet { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; position: fixed; z-index: 62; left: 50%; top: 50%; transform: translate(-50%, -50%); width: min(520px, calc(100vw - 24px)); max-height: calc(100vh - 24px); overflow-y: auto; padding: 12px; border-radius: 14px; background: var(--epi-slate-solid); border: 1px solid var(--epi-brass-line); box-shadow: 0 24px 60px rgba(0, 0, 0, 0.7); pointer-events: auto; }",
      scope + ".epiNav.open .epiNavSheet .epiBtn { width: auto; height: 44px; justify-content: flex-start; padding: 0 12px; font-size: 13px; }",
      scope + ".epiNav.open .epiNavSheet .epiSep { display: none; }",
      scope + ".epiNav.open .epiScrim { display: block; position: fixed; inset: 0; z-index: 61; background: rgba(4, 7, 11, 0.72); pointer-events: auto; }"
    ].join("\n");
  }
  const iconRules = Object.keys(ICONS).map(function (k) { return '[data-ic="' + k + '"]{--epi-ic:' + maskUrl(k) + "}"; }).join("\n");
  const CSS = [
    ":root { --epi-pad: 12px; --epi-gap: 8px; --epi-top-h: 36px; --epi-left-w: 320px; --epi-left-h: 62px; --epi-dock-w: 348px; --epi-dock-h: 0px; --epi-dock-cw: 0px; --epi-dock-ch: 0px; --epi-dock-gap: 0px; --epi-touch-h: 0px; --epi-btn: 34px;",
    "  --epi-slate: rgba(13, 18, 25, 0.86); --epi-slate-solid: #10161e; --epi-line: rgba(186, 204, 224, 0.18); --epi-brass: #e6a23c; --epi-brass-hi: #f7c774; --epi-brass-line: rgba(230, 162, 60, 0.46); --epi-ink: #eef2f6; --epi-ink-soft: #b2becb; --epi-emerald: #38c98a; }",
    "body { --epi-row2: calc(var(--epi-pad) + var(--epi-top-h) + var(--epi-gap)); --epi-mid-l: calc(var(--epi-pad) + var(--epi-left-w) + var(--epi-gap)); --epi-mid-r: calc(var(--epi-pad) + max(var(--epi-left-w), var(--epi-dock-cw)) + var(--epi-gap)); --epi-mid-top: var(--epi-row2); --epi-bottom-b: var(--epi-pad); }",
    "body:has(.epiHud:not(.hidden) .epiR-dock > :not(.hidden)) { --epi-dock-cw: var(--epi-dock-w); --epi-dock-ch: var(--epi-dock-h); --epi-dock-gap: var(--epi-gap); }",
    "body:has(" + MODALS + ") #milestoneToastHost { display: none; }",
    "body:has(#act1Ending:not(.hidden)) #touchControls, body:has(#act1Ending:not(.hidden)) #btnTouchInteract, body:has(#act1Ending:not(.hidden)) .epiR-top, body:has(#act1Ending:not(.hidden)) .epiR-bl, body:has(#act1Ending:not(.hidden)) .epiR-br { display: none !important; }",
    "body.epi-loading .epiHud, body.epi-loading #milestoneToastHost, body.epi-loading #epiTip, body.epi-loading #fpSettings { display: none !important; }",
    "body.epiReadingDoc #controlsCard, body.epiCinematic #controlsCard, body.act1CloseUp #controlsCard, body.epiHoldingTool #controlsCard { visibility: hidden !important; opacity: 0 !important; pointer-events: none !important; }",
    ".epiHud { position: fixed; inset: 0; pointer-events: none; font-family: var(--font-ui, 'Inter', system-ui, sans-serif); color: var(--epi-ink); }",
    ".epiHud button, .epiHud [tabindex], #milestoneToastHost button { pointer-events: auto; }",
    ".epiFade { transition: opacity 0.5s ease; }",
    "body.epiIdle .epiFade { opacity: 0.14; }",
    "body.workbenchActive #subtitleBar, body.epiIdle.workbenchActive #subtitleBar { opacity: 1 !important; }",
    /* Regions: fixed boxes derived from shared variables, so two regions can never overlap. */
    ".epiR-top { position: fixed; top: var(--epi-pad); left: var(--epi-pad); right: var(--epi-pad); height: var(--epi-top-h); display: flex; justify-content: space-between; align-items: center; gap: var(--epi-gap); }",
    ".epiStatus { display: flex; align-items: center; gap: 6px; flex: 0 1 auto; min-width: 0; overflow: hidden; height: 100%; }",
    ".epiNav { display: flex; align-items: center; gap: 4px; flex: 0 0 auto; height: 100%; }",
    ".epiR-left { position: fixed; top: var(--epi-row2); left: var(--epi-pad); width: var(--epi-left-w); max-height: 38vh; display: flex; flex-direction: column; align-items: flex-start; gap: 6px; overflow: hidden; }",
    ".epiR-mid, #milestoneToastHost { position: fixed; top: var(--epi-mid-top); left: var(--epi-mid-l); right: var(--epi-mid-r); width: auto; transform: none; z-index: 40; display: flex; flex-direction: column; align-items: center; gap: 6px; max-height: 34vh; overflow: hidden; pointer-events: none; }",
    ".epiR-dock { position: fixed; top: var(--epi-row2); right: var(--epi-pad); bottom: var(--epi-pad); width: var(--epi-dock-w); display: flex; flex-direction: column; justify-content: flex-start; gap: var(--epi-gap); }",
    ".epiR-dock > * { position: relative !important; inset: auto !important; width: auto !important; max-width: none !important; min-height: 0; max-height: 100%; flex: 0 1 auto; overflow-y: auto; pointer-events: auto; z-index: auto; }",
    ".epiR-bottom { position: fixed; left: var(--epi-mid-l); right: var(--epi-mid-r); bottom: var(--epi-bottom-b); display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 6px; max-height: 40vh; overflow: hidden; }",
    ".epiHud.epiWideBottom .epiR-bottom { left: var(--epi-pad); right: calc(var(--epi-pad) + var(--epi-dock-cw) + var(--epi-dock-gap)); }",
    ".epiR-bl { position: fixed; left: var(--epi-pad); bottom: var(--epi-pad); width: var(--epi-left-w); max-height: 40vh; display: flex; flex-direction: column; align-items: flex-start; justify-content: flex-end; gap: 6px; overflow: hidden; }",
    ".epiR-br { position: fixed; right: var(--epi-pad); bottom: var(--epi-pad); display: flex; justify-content: flex-end; }",
    "body:has(.epiHud:not(.hidden) .epiR-dock > :not(.hidden)) .epiR-br { display: none; }",
    /* Chips: icon and value. The label lives in the tooltip. */
    ".epiChip { position: relative; display: inline-flex; align-items: center; gap: 6px; height: 30px; padding: 0 10px 0 8px; border-radius: 8px; background: var(--epi-slate); border: 1px solid var(--epi-line); backdrop-filter: blur(8px); white-space: nowrap; flex: 0 0 auto; pointer-events: auto; cursor: default; outline: none; font: 700 12.5px/1 var(--font-mono, monospace); font-variant-numeric: tabular-nums; color: var(--epi-ink); }",
    ".epiChip .lbl, .epiChip .l { display: none; }",
    ".epiChip .sub { font-weight: 600; color: var(--epi-ink-soft); }",
    ".epiChip.amber, .epiChip.amber .val, .epiChip.amber .v { color: var(--epi-brass-hi); }",
    ".epiChip.emerald, .epiChip.emerald .val, .epiChip.emerald .v { color: var(--epi-emerald); }",
    "button.epiChip { cursor: pointer; }",
    ".epiChip:focus-visible, .epiBtn:focus-visible, .epiObj:focus-visible, .epiDot:focus-visible { border-color: var(--epi-brass-hi); box-shadow: 0 0 0 2px rgba(247, 199, 116, 0.35); }",
    "[data-ic]::before { content: ''; flex: none; width: 16px; height: 16px; background: currentColor; -webkit-mask: var(--epi-ic) center / contain no-repeat; mask: var(--epi-ic) center / contain no-repeat; }",
    ".epiChip[data-ic]::before { color: var(--epi-ink-soft); opacity: 0.9; }",
    /* Icon buttons: the text stays in the DOM as the accessible name and the menu label. */
    ".epiBtn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; width: var(--epi-btn); height: var(--epi-btn); padding: 0; border-radius: 8px; border: 1px solid var(--epi-line); background: var(--epi-slate); color: var(--epi-ink-soft); backdrop-filter: blur(8px); font: 600 0px/1 var(--font-ui, sans-serif); white-space: nowrap; overflow: hidden; flex: 0 0 auto; outline: none; cursor: pointer; transition: border-color 0.14s ease, color 0.14s ease, background 0.14s ease; }",
    ".epiBtn[data-ic]::before { width: 18px; height: 18px; }",
    ".epiBtn:hover { border-color: var(--epi-brass-line); color: var(--epi-ink); }",
    ".epiBtn.active { border-color: var(--epi-brass); color: #17110a; background: linear-gradient(180deg, #f1b955, #cf8a25); }",
    ".epiBtn.alert { border-color: var(--epi-brass); color: var(--epi-brass-hi); animation: epiPulse 1.3s ease-in-out infinite; }",
    ".epiBtn.primary { border-color: var(--epi-brass-line); color: var(--epi-brass-hi); }",
    ".epiBtn.hidden { display: none !important; }",
    ".epiBtn[data-ic='sound'][data-label$='Off'] { --epi-ic: " + maskUrl("mute") + "; color: #f28b82; }",
    "@keyframes epiPulse { 0%, 100% { box-shadow: 0 0 0 0 rgba(230, 162, 60, 0.6); } 50% { box-shadow: 0 0 0 7px rgba(230, 162, 60, 0); } }",
    ".epiSep { width: 1px; height: 18px; margin: 0 3px; background: var(--epi-line); flex: none; }",
    ".epiNavToggle { display: none; }",
    ".epiScrim { display: none; }",
    ".epiNavSheet { display: contents; }",
    ".epiR-top:has(.epiNav.open) { z-index: 60; }",
    ".epiQueued { display: none !important; }",
    ".epiSeg { display: inline-flex; align-items: center; gap: 2px; padding: 2px; height: 30px; border-radius: 8px; background: var(--epi-slate); border: 1px solid var(--epi-line); backdrop-filter: blur(8px); pointer-events: auto; }",
    ".epiSeg button { min-width: 28px; height: 24px; padding: 0 6px; border-radius: 6px; border: 0; background: transparent; color: var(--epi-ink-soft); font: 700 11px/1 var(--font-mono, monospace); cursor: pointer; }",
    ".epiSeg button.active { background: rgba(230, 162, 60, 0.9); color: #17110a; }",
    ".epiSeg button:disabled { opacity: 0.4; cursor: default; }",
    /* Objective line and campaign arc dots. */
    ".epiObj { position: relative; display: flex; align-items: center; gap: 8px; width: 100%; height: 34px; padding: 0 10px 2px; border-radius: 9px; background: var(--epi-slate); border: 1px solid var(--epi-brass-line); backdrop-filter: blur(8px); color: var(--epi-ink); font: 650 13px/1 var(--font-ui, sans-serif); text-align: left; overflow: hidden; outline: none; cursor: pointer; }",
    ".epiObj[data-ic]::before { color: var(--epi-brass-hi); }",
    ".epiObjText { flex: 1 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }",
    ".epiObjCount { flex: none; font: 700 12px/1 var(--font-mono, monospace); color: var(--epi-brass-hi); font-variant-numeric: tabular-nums; }",
    ".epiObjCount:empty { display: none; }",
    ".epiObjBar { position: absolute; left: 0; right: 0; bottom: 0; height: 2px; background: rgba(186, 204, 224, 0.12); }",
    ".epiObjBar i { display: block; height: 100%; width: 0%; background: var(--epi-brass); transition: width 0.3s ease; }",
    ".epiArc { display: flex; align-items: center; gap: 0; height: 22px; padding: 0 4px 0 9px; border-radius: 999px; background: var(--epi-slate); border: 1px solid var(--epi-line); backdrop-filter: blur(8px); pointer-events: auto; }",
    ".epiArcTag { font: 700 9.5px/1 var(--font-mono, monospace); letter-spacing: 0.1em; text-transform: uppercase; color: var(--epi-ink-soft); margin-right: 4px; white-space: nowrap; }",
    ".epiDot { position: relative; width: 22px; height: 20px; padding: 0; border: 0; background: transparent; outline: none; cursor: pointer; border-radius: 6px; }",
    ".epiDot::after { content: ''; position: absolute; left: 50%; top: 50%; width: 8px; height: 8px; margin: -4px 0 0 -4px; border-radius: 50%; background: #4a5666; box-sizing: border-box; }",
    ".epiDot.done::after { background: var(--epi-emerald); }",
    ".epiDot.active::after { width: 10px; height: 10px; margin: -5px 0 0 -5px; background: var(--epi-brass); box-shadow: 0 0 0 3px rgba(230, 162, 60, 0.28); }",
    ".epiDot + .epiDot::before { content: ''; position: absolute; right: 50%; top: 50%; width: 10px; height: 1px; margin-right: 6px; background: rgba(186, 204, 224, 0.3); }",
    /* Prompt, first-time key hint, key caps. */
    ".epiPrompt { display: inline-flex; align-items: center; gap: 8px; max-width: 100%; height: 32px; padding: 0 14px 0 6px; border-radius: 999px; background: rgba(12, 17, 23, 0.9); border: 1px solid var(--epi-brass-line); color: var(--epi-ink); font: 600 12.5px/1 var(--font-ui, sans-serif); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; box-shadow: 0 8px 20px rgba(0, 0, 0, 0.5); position: static; transform: none; }",
    ".epiKbd, .epiPrompt kbd { display: inline-block; min-width: 20px; padding: 3px 6px; margin: 0; border-radius: 5px; background: rgba(14, 19, 27, 0.72); border: 1px solid var(--epi-brass-line); color: var(--epi-brass-hi); font: 700 11px/1 var(--font-mono, monospace); text-align: center; text-shadow: 0 1px 2px rgba(0, 0, 0, 0.9); }",
    ".epiHint { display: flex; flex-wrap: wrap; gap: 4px 12px; max-width: 100%; padding: 7px 10px; border-radius: 9px; background: rgba(11, 15, 21, 0.8); border: 1px solid var(--epi-line); font: 600 11px/1 var(--font-ui, sans-serif); color: var(--epi-ink-soft); animation: epiHintOut 0.6s ease 9s forwards; }",
    ".epiHint span { display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }",
    "@keyframes epiHintOut { to { opacity: 0; visibility: hidden; } }",
    /* Notification stack: one place for every toast and dialog. */
    ".epiToast { display: flex; align-items: center; gap: 10px; width: min(460px, 100%); min-height: 46px; padding: 7px 8px 7px 10px; border-radius: 11px; background: rgba(12, 17, 24, 0.95); border: 1px solid var(--epi-brass-line); box-shadow: 0 14px 34px rgba(0, 0, 0, 0.55); backdrop-filter: blur(10px); pointer-events: auto; animation: epiToastIn 0.22s ease; }",
    ".epiToast.hidden { display: none !important; }",
    "@keyframes epiToastIn { from { opacity: 0; transform: translateY(-6px); } to { opacity: 1; transform: none; } }",
    ".epiToastIc { flex: none; width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center; color: var(--epi-brass-hi); background: rgba(230, 162, 60, 0.14); border: 1px solid var(--epi-brass-line); }",
    ".epiSvg { width: 16px; height: 16px; display: block; }",
    ".epiToastMain { flex: 1 1 auto; min-width: 0; outline: none; }",
    ".epiToastTitle { font: 700 13px/1.2 var(--font-ui, sans-serif); color: var(--epi-ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }",
    ".epiToastText { margin-top: 2px; font: 500 11.5px/1.25 var(--font-ui, sans-serif); color: var(--epi-ink-soft); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }",
    ".epiToastActs { display: flex; gap: 6px; flex: none; }",
    ".epiToastBtn { height: 30px; padding: 0 12px; border-radius: 8px; border: 1px solid var(--epi-line); background: rgba(22, 30, 40, 0.95); color: var(--epi-ink); font: 650 12px/1 var(--font-ui, sans-serif); cursor: pointer; white-space: nowrap; }",
    ".epiToastBtn.primary { border-color: var(--epi-brass-hi); background: linear-gradient(180deg, #f1b955, #cf8a25); color: #17110a; }",
    ".epiToastBtn.icon { width: 30px; padding: 0; display: grid; place-items: center; color: var(--epi-ink-soft); }",
    /* Tooltip. */
    "#epiTip { position: fixed; left: -9999px; top: -9999px; z-index: 200; width: max-content; min-width: 150px; max-width: min(320px, calc(100vw - 16px)); padding: 10px 12px; border-radius: 10px; border: 1px solid var(--epi-brass-line); background: linear-gradient(180deg, rgba(22, 30, 41, 0.98), rgba(12, 17, 24, 0.985)); box-shadow: 0 18px 44px rgba(0, 0, 0, 0.66), inset 0 1px 0 rgba(255, 228, 170, 0.08); color: var(--epi-ink); font: 500 12.5px/1.4 var(--font-ui, 'Inter', system-ui, sans-serif); pointer-events: none; visibility: hidden; opacity: 0; transform: translateY(3px); transition: opacity 0.1s ease, transform 0.1s ease; box-sizing: border-box; }",
    "#epiTip.on { visibility: visible; opacity: 1; transform: none; }",
    "#epiTip .tHd { display: flex; align-items: center; gap: 8px; }",
    "#epiTip .tIc { flex: none; color: var(--epi-brass-hi); }",
    "#epiTip .tTitle { flex: 1 1 auto; font: 700 13.5px/1.2 var(--font-ui, sans-serif); color: #fbf3e0; }",
    "#epiTip .tBadge { flex: none; font: 700 9.5px/1.2 var(--font-mono, monospace); letter-spacing: 0.08em; text-transform: uppercase; color: var(--epi-brass-hi); white-space: nowrap; }",
    "#epiTip .tBody { margin-top: 6px; display: grid; gap: 3px; color: #cdd7e2; }",
    "#epiTip .tRows { margin-top: 7px; display: grid; grid-template-columns: auto auto; gap: 3px 16px; font: 600 11.5px/1.3 var(--font-mono, monospace); }",
    "#epiTip .tRows span { color: var(--epi-ink-soft); } #epiTip .tRows b { text-align: right; color: var(--epi-ink); font-variant-numeric: tabular-nums; }",
    "#epiTip .tKeys { margin-top: 8px; padding-top: 7px; border-top: 1px solid var(--epi-line); display: grid; grid-template-columns: auto 1fr; gap: 4px 8px; align-items: center; font: 600 11.5px/1.2 var(--font-ui, sans-serif); color: var(--epi-ink-soft); }",
    "#epiTip .tKeys kbd { justify-self: start; }",
    iconRules,
    /* Large screens: the same layout, one size up. */
    "@media (min-width: 1800px) and (min-height: 1000px) {",
    "  :root { --epi-pad: 16px; --epi-top-h: 42px; --epi-btn: 40px; --epi-left-w: 372px; --epi-dock-w: 400px; }",
    "  .epiChip { height: 36px; padding: 0 12px 0 10px; font-size: 14.5px; }",
    "  [data-ic]::before { width: 18px; height: 18px; } .epiBtn[data-ic]::before { width: 21px; height: 21px; }",
    "  .epiObj { height: 40px; font-size: 15px; } .epiObjCount { font-size: 13.5px; }",
    "  .epiArc { height: 26px; } .epiArcTag { font-size: 10.5px; }",
    "  .epiToast { width: min(520px, 100%); min-height: 54px; } .epiToastTitle { font-size: 15px; } .epiToastText { font-size: 13px; }",
    "  .epiPrompt { height: 38px; font-size: 14.5px; } .epiHint { font-size: 12.5px; }",
    "}",
    /* Medium widths: narrower side columns. */
    "@media (max-width: 999px) { :root { --epi-pad: 8px; --epi-left-w: 232px; --epi-dock-w: 300px; } }",
    /* Compact (phone or short window): the nav collapses into one menu button that opens a labeled sheet. */
    navSheetRules(".epiHud.epiMenuOnly "),
    "@media (max-width: 899px), (max-height: 460px) {",
    "  :root { --epi-top-h: 40px; --epi-btn: 40px; }",
    navSheetRules(""),
    "  body.epiIdle .epiR-top.epiFade { opacity: 0.92; }",
    "  .epiChip { height: 32px; }",
    "  .epiToast { min-height: 44px; }",
    "}",
    "@media (pointer: coarse) { body.epiIdle .epiR-top.epiFade { opacity: 0.92; } }",
    /* Narrow (portrait phone): one column, the dock becomes a bottom sheet. */
    "@media (max-width: 699px) {",
    "  :root { --epi-left-w: calc(100vw - 16px); --epi-dock-w: calc(100vw - 16px); --epi-dock-h: min(54vh, 470px); }",
    "  body { --epi-mid-l: var(--epi-pad); --epi-mid-r: var(--epi-pad); --epi-mid-top: calc(var(--epi-row2) + var(--epi-left-h) + var(--epi-gap)); --epi-bottom-b: calc(var(--epi-pad) + max(var(--epi-dock-ch), var(--epi-touch-h)) + var(--epi-gap)); }",
    "  body:has(.epiHud:not(.hidden) .epiR-dock > :not(.hidden)) { --epi-bottom-b: calc(var(--epi-pad) + var(--epi-dock-h) + var(--epi-gap)); }",
    "  .epiR-left { max-height: var(--epi-left-h); }",
    "  .epiStatus { gap: 4px; }",
    "  .epiToastText { white-space: normal; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }",
    "  .epiNav.open .epiNavSheet { grid-template-columns: minmax(0, 1fr); }",
    "  .epiChip { padding: 0 7px 0 6px; gap: 4px; font-size: 12px; }",
    "  .epiChip .sub, .epiChip.epiOpt { display: none; }",
    "  .epiR-dock { top: auto; left: var(--epi-pad); height: var(--epi-dock-h); justify-content: flex-end; }",
    "  .epiR-bl { width: auto; max-width: 46vw; }",
    "  .epiR-mid, #milestoneToastHost { max-height: 20vh; }",
    "  .epiR-bottom { max-height: 22vh; }",
    "  .epiHud.epiWideBottom .epiR-bottom { right: var(--epi-pad); }",
    "}",
    "@media (prefers-reduced-motion: reduce) { .epiFade, #epiTip, .epiToast, .epiObjBar i { transition: none; animation: none; } }"
  ].join("\n");

  function ensureCss() {
    if (document.getElementById("epiHudCss")) return;
    const st = document.createElement("style");
    st.id = "epiHudCss";
    st.textContent = CSS;
    document.head.appendChild(st);
  }

  /* ---------- Tooltip engine ---------- */
  const providers = new WeakMap();
  let tipEl = null, tipTarget = null, tipTimer = null, tipVisible = false, suppressClick = false, pressTimer = null;
  const SHOW_DELAY = 220, LONG_PRESS = 450;

  function list(raw) {
    return raw ? String(raw).split("|").map(function (x) { return x.trim(); }).filter(Boolean) : [];
  }
  function pairs(raw) {
    return list(raw).map(function (x) { const i = x.indexOf("="); return i < 0 ? [x, ""] : [x.slice(0, i).trim(), x.slice(i + 1).trim()]; });
  }

  function readSpec(el) {
    const fn = providers.get(el);
    const dyn = fn ? (fn(el) || {}) : {};
    const a = function (n) { return el.getAttribute("data-tip-" + n) || ""; };
    const spec = {
      title: dyn.title || a("title"),
      badge: dyn.badge || a("badge"),
      icon: dyn.icon || a("icon") || el.getAttribute("data-ic") || "",
      body: dyn.body || list(a("body")),
      rows: dyn.rows || pairs(a("rows")),
      keys: dyn.keys || pairs(a("keys")),
      follow: el.hasAttribute("data-tip-follow")
    };
    if (el.hasAttribute("data-tip-live")) {
      const live = (el.getAttribute("data-label") || el.textContent || "").replace(/^\[[^\]]+\]\s*/, "").trim();
      if (live && live.toLowerCase() !== spec.title.toLowerCase()) spec.badge = live;
    }
    if (typeof spec.body === "string") spec.body = list(spec.body);
    if (!spec.title && !spec.body.length && !spec.rows.length && !spec.keys.length) return null;
    return spec;
  }

  function renderTip(spec) {
    let h = "";
    if (spec.title || spec.badge) {
      h += '<div class="tHd">' + (spec.icon && ICONS[spec.icon] ? '<span class="tIc">' + svg(spec.icon) + "</span>" : "") +
        '<div class="tTitle">' + esc(spec.title) + "</div>" + (spec.badge ? '<span class="tBadge">' + esc(spec.badge) + "</span>" : "") + "</div>";
    }
    if (spec.body.length) h += '<div class="tBody">' + spec.body.map(function (l) { return "<div>" + esc(l) + "</div>"; }).join("") + "</div>";
    if (spec.rows.length) h += '<div class="tRows">' + spec.rows.map(function (r) { return "<span>" + esc(r[0]) + "</span><b>" + esc(r[1]) + "</b>"; }).join("") + "</div>";
    if (spec.keys.length) h += '<div class="tKeys">' + spec.keys.map(function (k) { return '<kbd class="epiKbd">' + esc(k[0]) + "</kbd><span>" + esc(k[1]) + "</span>"; }).join("") + "</div>";
    tipEl.innerHTML = h;
  }

  function ensureTip() {
    if (tipEl && tipEl.isConnected) return tipEl;
    tipEl = document.createElement("div");
    tipEl.id = "epiTip";
    tipEl.setAttribute("role", "tooltip");
    document.body.appendChild(tipEl);
    return tipEl;
  }

  function positionTip(target, ev) {
    const r = target.getBoundingClientRect();
    const follow = target.hasAttribute("data-tip-follow") && ev && typeof ev.clientX === "number";
    const p = placeTip(r, tipEl.offsetWidth, tipEl.offsetHeight, root.innerWidth, root.innerHeight, follow ? { x: ev.clientX, y: ev.clientY } : null);
    tipEl.style.left = p.x + "px";
    tipEl.style.top = p.y + "px";
  }

  function showTip(target, ev) {
    const spec = readSpec(target);
    if (!spec) return false;
    ensureTip();
    renderTip(spec);
    tipEl.style.left = "0px";
    tipEl.style.top = "0px";
    positionTip(target, ev);
    tipEl.classList.add("on");
    if (tipTarget && tipTarget !== target) tipTarget.removeAttribute("aria-describedby");
    tipTarget = target;
    target.setAttribute("aria-describedby", "epiTip");
    tipVisible = true;
    return true;
  }

  function hideTip() {
    clearTimeout(tipTimer);
    tipTimer = null;
    if (tipTarget) tipTarget.removeAttribute("aria-describedby");
    tipTarget = null;
    tipVisible = false;
    if (tipEl) {
      tipEl.classList.remove("on");
      tipEl.style.left = "-9999px";
      tipEl.style.top = "-9999px";
    }
  }

  function tipTargetOf(node) {
    return node && node.closest ? node.closest("[data-tip-title], [data-tip-body], [data-tip-rows], [data-tip-keys], [data-epi-tip]") : null;
  }

  function initTips() {
    document.addEventListener("pointerover", function (e) {
      if (e.pointerType === "touch") return;
      const t = tipTargetOf(e.target);
      if (!t) { hideTip(); return; }
      if (t === tipTarget) return;
      clearTimeout(tipTimer);
      if (tipVisible) { showTip(t, e); return; }
      tipTimer = setTimeout(function () { showTip(t, e); }, SHOW_DELAY);
    });
    document.addEventListener("pointermove", function (e) {
      if (e.pointerType === "touch" || !tipVisible || !tipTarget) return;
      if (tipTarget.hasAttribute("data-tip-follow")) positionTip(tipTarget, e);
    });
    document.addEventListener("pointerout", function (e) {
      if (e.pointerType === "touch") return;
      const from = tipTargetOf(e.target);
      if (!from) return;
      const to = e.relatedTarget ? tipTargetOf(e.relatedTarget) : null;
      if (to !== from) { clearTimeout(tipTimer); if (!to) hideTip(); }
    });
    document.addEventListener("focusin", function (e) {
      const t = tipTargetOf(e.target);
      if (t && e.target.matches && e.target.matches(":focus-visible")) showTip(t);
    });
    document.addEventListener("focusout", function () { hideTip(); });
    // Touch: long-press any target; tap a target that is not a control.
    document.addEventListener("pointerdown", function (e) {
      if (e.pointerType !== "touch") { hideTip(); return; }
      const t = tipTargetOf(e.target);
      clearTimeout(pressTimer);
      if (!t) { hideTip(); return; }
      const isControl = !!e.target.closest("button, a, input, select, textarea");
      if (!isControl) {
        if (tipTarget === t) hideTip(); else showTip(t);
        return;
      }
      pressTimer = setTimeout(function () { if (showTip(t)) suppressClick = true; }, LONG_PRESS);
    }, true);
    const endPress = function () { clearTimeout(pressTimer); };
    document.addEventListener("pointerup", endPress, true);
    document.addEventListener("pointercancel", endPress, true);
    document.addEventListener("click", function (e) {
      if (!suppressClick) return;
      suppressClick = false;
      e.preventDefault();
      e.stopPropagation();
    }, true);
    document.addEventListener("contextmenu", function (e) { if (tipVisible && tipTargetOf(e.target)) e.preventDefault(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") hideTip(); }, true);
    document.addEventListener("scroll", hideTip, true);
    root.addEventListener("blur", hideTip);
  }

  /* ---------- Notification stack ---------- */
  const toasts = [];

  function notifyHost() {
    let host = document.getElementById("milestoneToastHost");
    if (!host) {
      host = document.createElement("div");
      host.id = "milestoneToastHost";
      host.setAttribute("aria-live", "polite");
      document.body.appendChild(host);
    }
    return host;
  }

  function maxToasts() {
    return (root.innerWidth < 900 || root.innerHeight < 520) ? 1 : 2;
  }

  function syncToasts() {
    const cap = maxToasts();
    let shown = 0;
    notifyHost().querySelectorAll(".epiToast").forEach(function (el) {
      // Write the class only when it changes: a no-op classList write still fires the adoptToast observer.
      const queue = !el.classList.contains("hidden") && shown >= cap;
      if (el.classList.contains("epiQueued") !== queue) el.classList.toggle("epiQueued", queue);
      if (!el.classList.contains("hidden")) shown++;
    });
  }

  // Adopt an element another module owns (it toggles .hidden itself) as a toast in the stack.
  function adoptToast(el) {
    el.classList.add("epiToast");
    notifyHost().appendChild(el);
    new MutationObserver(function () { syncToasts(); if (!el.classList.contains("hidden")) wake(); }).observe(el, { attributes: true, attributeFilter: ["class"] });
    syncToasts();
  }

  function toast(o) {
    const host = notifyHost();
    if (o.id) dismissToast(o.id);
    const el = document.createElement("div");
    el.className = "epiToast" + (o.className ? " " + o.className : "");
    if (o.id) el.dataset.toastId = o.id;
    const acts = (o.actions || []).map(function (a, i) {
      return '<button type="button" class="epiToastBtn' + (a.primary ? " primary" : "") + '" data-act="' + i + '"' + (a.id ? ' id="' + esc(a.id) + '"' : "") + ">" + esc(a.label) + "</button>";
    }).join("");
    el.innerHTML =
      '<span class="epiToastIc">' + svg(o.icon || "star") + "</span>" +
      '<div class="epiToastMain" tabindex="0"><div class="epiToastTitle">' + esc(o.title) + "</div>" + (o.text ? '<div class="epiToastText">' + esc(o.text) + "</div>" : "") + "</div>" +
      '<div class="epiToastActs">' + acts + (o.closable === false ? "" : '<button type="button" class="epiToastBtn icon" data-act="x" aria-label="Dismiss"' + (o.closeId ? ' id="' + esc(o.closeId) + '"' : "") + ">" + svg("close") + "</button>") + "</div>";
    const main = el.querySelector(".epiToastMain");
    if (o.detail || o.rows) {
      main.setAttribute("data-epi-tip", "1");
      providers.set(main, function () { return { title: o.title, badge: o.badge || "", icon: o.icon || "star", body: [].concat(o.detail || []), rows: o.rows || [] }; });
    }
    const rec = { id: o.id || null, el: el, timer: null, onDismiss: o.onDismiss || null };
    el.addEventListener("click", function (e) {
      const b = e.target.closest("[data-act]");
      if (!b) return;
      const k = b.getAttribute("data-act");
      const a = k === "x" ? null : (o.actions || [])[Number(k)];
      removeToast(rec, true);
      if (a && a.onClick) a.onClick();
    });
    host.appendChild(el);
    toasts.push(rec);
    if (o.ttl) {
      // The countdown restarts while a dialog covers the stack, so a toast is never spent unseen.
      const tick = function () {
        if (document.querySelector(MODALS)) rec.timer = setTimeout(tick, o.ttl);
        else removeToast(rec, true);
      };
      rec.timer = setTimeout(tick, o.ttl);
    }
    syncToasts();
    wake();
    return { el: el, dismiss: function () { removeToast(rec, true); } };
  }

  function removeToast(rec, notify) {
    const i = toasts.indexOf(rec);
    if (i < 0) return;
    toasts.splice(i, 1);
    clearTimeout(rec.timer);
    if (tipTarget && rec.el.contains(tipTarget)) hideTip();
    if (rec.el.parentNode) rec.el.parentNode.removeChild(rec.el);
    syncToasts();
    if (notify && rec.onDismiss) rec.onDismiss();
  }

  function dismissToast(id) {
    toasts.filter(function (t) { return t.id === id; }).forEach(function (t) { removeToast(t, false); });
  }

  /* ---------- Idle fade ---------- */
  let fadeEnabled = true, idleTimer = null;
  const IDLE_MS = 4500;

  function setIdle(on) {
    document.body.classList.toggle("epiIdle", !!on && fadeEnabled);
  }
  function wake() {
    setIdle(false);
    clearTimeout(idleTimer);
    if (fadeEnabled) idleTimer = setTimeout(function () { setIdle(true); }, IDLE_MS);
  }
  function initFade() {
    document.addEventListener("mousemove", function (e) {
      // Looking around (pointer lock or a held drag) keeps the HUD faded; a free cursor brings it back.
      if (document.pointerLockElement || e.buttons) { if (!document.body.classList.contains("epiIdle")) { clearTimeout(idleTimer); idleTimer = setTimeout(function () { setIdle(true); }, 900); } return; }
      wake();
    }, { passive: true });
    document.addEventListener("pointerlockchange", function () {
      if (document.pointerLockElement) { clearTimeout(idleTimer); idleTimer = setTimeout(function () { setIdle(true); }, 900); } else wake();
    });
    document.addEventListener("touchstart", function (e) {
      if (e.target.closest && e.target.closest(".epiHud, #milestoneToastHost")) wake();
    }, { passive: true });
    document.addEventListener("focusin", function (e) { if (e.target.closest && e.target.closest(".epiHud")) wake(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" || e.key === "Tab") wake(); });
    // Content marked data-epi-wake (objective, campaign arc) brings the HUD back when it changes.
    new MutationObserver(function (muts) {
      for (let i = 0; i < muts.length; i++) {
        const n = muts[i].target.nodeType === 1 ? muts[i].target : muts[i].target.parentElement;
        if (n && n.closest && n.closest("[data-epi-wake]")) { wake(); return; }
      }
    }).observe(document.body, { subtree: true, childList: true, characterData: true });
    wake();
  }

  /* ---------- Icon button labels, nav menu sheet, first-time hints ---------- */
  function syncLabel(btn) {
    const t = (btn.textContent || "").trim();
    if (btn.getAttribute("data-label") !== t) btn.setAttribute("data-label", t);
  }

  // Call once per HUD root after its markup exists.
  function initRoot(rootEl) {
    ensureCss();
    rootEl.classList.add("epiHud");
    rootEl.querySelectorAll(".epiBtn").forEach(syncLabel);
    new MutationObserver(function (muts) {
      for (let i = 0; i < muts.length; i++) {
        const n = muts[i].target.nodeType === 1 ? muts[i].target : muts[i].target.parentElement;
        const b = n && n.closest ? n.closest(".epiBtn") : null;
        if (b) syncLabel(b);
      }
    }).observe(rootEl, { subtree: true, childList: true, characterData: true });
    const nav = rootEl.querySelector(".epiNav");
    if (nav && !nav.querySelector(".epiNavToggle")) {
      const sheet = document.createElement("div");
      sheet.className = "epiNavSheet";
      while (nav.firstChild) sheet.appendChild(nav.firstChild);
      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "epiBtn epiNavToggle";
      toggle.setAttribute("data-ic", "menu");
      toggle.setAttribute("data-tip-title", "Menu");
      toggle.textContent = "Menu";
      const scrim = document.createElement("div");
      scrim.className = "epiScrim";
      nav.appendChild(toggle);
      nav.appendChild(scrim);
      nav.appendChild(sheet);
      const setOpen = function (on) { nav.classList.toggle("open", on); hideTip(); };
      toggle.addEventListener("click", function () { setOpen(!nav.classList.contains("open")); });
      scrim.addEventListener("click", function () { setOpen(false); });
      sheet.addEventListener("click", function (e) { if (e.target.closest(".epiBtn")) setOpen(false); });
      document.addEventListener("keydown", function (e) { if (e.key === "Escape") setOpen(false); });
    }
    wake();
  }

  function hintSeen(key) {
    try { return root.localStorage.getItem("epiphany_hint_" + key) === "1"; } catch (_) { return false; }
  }

  // Show a row of key hints once per browser, for nine seconds, inside the given region element.
  function hintOnce(key, regionEl, keys) {
    if (!regionEl || hintSeen(key)) return null;
    if (root.innerWidth < 700 || (root.matchMedia && root.matchMedia("(pointer: coarse)").matches)) return null;
    try { root.localStorage.setItem("epiphany_hint_" + key, "1"); } catch (_) {}
    regionEl.querySelectorAll(".epiHint").forEach(function (old) { old.parentNode.removeChild(old); });
    const el = document.createElement("div");
    el.className = "epiHint";
    el.innerHTML = keys.map(function (k) { return '<span><kbd class="epiKbd">' + esc(k[0]) + "</kbd>" + esc(k[1]) + "</span>"; }).join("");
    regionEl.appendChild(el);
    setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, 9800);
    return el;
  }

  function keysAttr(keys) {
    return keys.map(function (k) { return k[0] + "=" + k[1]; }).join("|");
  }

  function init() {
    ensureCss();
    ensureTip();
    initTips();
    initFade();
    root.addEventListener("resize", syncToasts);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init, { once: true });
  else init();

  let microNoticeTimer = null;
  function showNotice(text, sec) {
    const el = document.getElementById("noticeLine");
    if (!el || !text) return;
    el.textContent = String(text);
    el.classList.remove("hidden");
    if (microNoticeTimer) clearTimeout(microNoticeTimer);
    const ms = Math.max(1800, Math.round((sec || Math.max(3, String(text).length * 0.065)) * 1000));
    microNoticeTimer = setTimeout(function () {
      microNoticeTimer = null;
      el.classList.add("hidden");
    }, ms);
  }
  function clearNotice() {
    if (microNoticeTimer) { clearTimeout(microNoticeTimer); microNoticeTimer = null; }
    const el = document.getElementById("noticeLine");
    if (el) el.classList.add("hidden");
  }
  function setReadingDoc(on) {
    if (typeof document !== "undefined" && document.body) {
      document.body.classList.toggle("epiReadingDoc", !!on);
    }
  }

  root.EPI_HUD = {
    svg: svg,
    esc: esc,
    initRoot: initRoot,
    toast: toast,
    dismissToast: dismissToast,
    adoptToast: adoptToast,
    syncToasts: syncToasts,
    notifyHost: notifyHost,
    hintOnce: hintOnce,
    keysAttr: keysAttr,
    wake: wake,
    showNotice: showNotice,
    clearNotice: clearNotice,
    setReadingDoc: setReadingDoc,
    setIdleFade: function (on) { fadeEnabled = !!on; if (!on) { clearTimeout(idleTimer); setIdle(false); } else wake(); },
    tip: { provide: function (el, fn) { el.setAttribute("data-epi-tip", "1"); providers.set(el, fn); }, show: showTip, hide: hideTip, isOpen: function () { return tipVisible; } },
    placeTip: placeTip,
    objectiveLine: objectiveLine,
    declutterLabels: declutterLabels
  };
})(typeof window !== "undefined" ? window : globalThis);
