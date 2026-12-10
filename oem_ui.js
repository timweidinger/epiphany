/* Epiphany Act 3+: Executive War-Room UI (OEM Contracts, Supply & Quality Audits, Live P&L & Credit)
 * Dark-slate / warm-amber executive modal wired to oem_supply.js and factory_3d.js.
 * ZERO em dashes, ZERO border-left stripes, ZERO menu narration, custom dark-steel/amber scrollbars.
 */
(function (root) {
  "use strict";

  let cfg = null;
  let styleEl = null;
  let modalEl = null;
  let isOpenFlag = false;
  let activeTab = "contracts"; // contracts | supply | pnl | org
  let notice = null; // { text, tone }

  function getOemApi() {
    return root.EPIPHANY_OEM_SUPPLY || null;
  }

  function getOrgApi() {
    return root.EPIPHANY_ORG_HIRING || null;
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtUsd(n) {
    const num = Number(n || 0);
    const sign = num < 0 ? "-" : "";
    const abs = Math.abs(num);
    if (abs >= 1000000) return sign + "$" + (abs / 1000000).toFixed(2) + "M";
    return sign + "$" + Math.round(abs).toLocaleString();
  }

  function fmtCompactUsd(n) {
    const num = Number(n || 0);
    const sign = num < 0 ? "-" : "";
    const abs = Math.abs(num);
    if (abs >= 1000000) return sign + "$" + (abs / 1000000).toFixed(1) + "M";
    if (abs >= 10000) return sign + "$" + Math.round(abs / 1000) + "K";
    if (abs >= 1000) return sign + "$" + (abs / 1000).toFixed(1) + "K";
    return sign + "$" + Math.round(abs);
  }

  function playSfx(key) {
    if (cfg && typeof cfg.playSfx === "function") {
      cfg.playSfx(key);
    }
  }

  function showNotice(text, tone) {
    notice = { text: text, tone: tone || "amber" };
  }

  function injectStyles() {
    if (styleEl && styleEl.parentNode) return;
    styleEl = document.createElement("style");
    styleEl.id = "epiphanyOemStyles";
    styleEl.textContent = [
      "#oemModal {",
      "  position: fixed; inset: 0; z-index: 36;",
      "  display: flex; align-items: center; justify-content: center;",
      "  padding: 12px; background: rgba(5, 8, 13, 0.78); backdrop-filter: blur(10px);",
      "  font-family: var(--font-ui);",
      "}",
      "#oemModal.hidden { display: none !important; }",
      ".oemShell {",
      "  width: min(1160px, calc(100vw - 24px)); height: min(800px, calc(100vh - 24px));",
      "  display: flex; flex-direction: column; border-radius: 15px;",
      "  background: #0d131b; border: 1px solid rgba(230, 162, 60, 0.44);",
      "  box-shadow: 0 28px 72px rgba(0, 0, 0, 0.78); overflow: hidden;",
      "}",
      ".oemHeader {",
      "  display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;",
      "  padding: 12px 18px; background: #121a24; border-bottom: 1px solid rgba(186, 204, 224, 0.16);",
      "}",
      ".oemEyebrow {",
      "  font: 700 10px/1 var(--font-mono); color: #e6a23c; letter-spacing: 0.14em; text-transform: uppercase;",
      "}",
      ".oemTitle { margin: 3px 0 0; font-size: 17px; font-weight: 700; color: #eef2f6; }",
      ".oemTopRight { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }",
      ".oemPill {",
      "  display: inline-flex; align-items: center; gap: 5px; padding: 5px 10px; border-radius: 999px;",
      "  font: 700 11px/1 var(--font-mono); font-variant-numeric: tabular-nums; white-space: nowrap;",
      "  background: rgba(18, 26, 36, 0.92); border: 1px solid rgba(186, 204, 224, 0.20); color: #eef2f6;",
      "}",
      ".oemPill.amber { border-color: rgba(230, 162, 60, 0.52); color: #f7c774; background: rgba(46, 34, 15, 0.72); }",
      ".oemPill.emerald { border-color: rgba(56, 201, 138, 0.52); color: #6ef5b8; background: rgba(15, 42, 32, 0.72); }",
      ".oemPill.cyan { border-color: rgba(87, 188, 232, 0.52); color: #7ee3ff; background: rgba(14, 38, 52, 0.72); }",
      ".oemPill.danger { border-color: rgba(224, 90, 79, 0.62); color: #ff9c94; background: rgba(54, 20, 20, 0.78); }",
      ".oemCloseBtn {",
      "  padding: 7px 12px; border-radius: 8px; border: 1px solid rgba(186, 204, 224, 0.24);",
      "  background: rgba(20, 28, 38, 0.92); color: #eef2f6; font: 600 12px/1 var(--font-ui);",
      "  transition: border-color 0.14s ease, background 0.14s ease;",
      "}",
      ".oemCloseBtn:hover { border-color: rgba(230, 162, 60, 0.62); background: rgba(32, 42, 55, 0.95); }",
      ".oemTabs {",
      "  display: flex; align-items: center; gap: 6px; padding: 9px 18px; background: #0f1620;",
      "  border-bottom: 1px solid rgba(186, 204, 224, 0.14); overflow-x: auto;",
      "  scrollbar-width: thin; scrollbar-color: rgba(230, 162, 60, 0.55) rgba(10, 14, 19, 0.9);",
      "}",
      ".oemTabBtn {",
      "  display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; border-radius: 8px;",
      "  border: 1px solid rgba(186, 204, 224, 0.16); background: rgba(18, 25, 34, 0.92);",
      "  color: #b2becb; font: 600 12px/1.1 var(--font-ui); white-space: nowrap;",
      "  transition: border-color 0.14s ease, color 0.14s ease, background 0.14s ease;",
      "}",
      ".oemTabBtn:hover { border-color: rgba(230, 162, 60, 0.48); color: #eef2f6; }",
      ".oemTabBtn.active { border-color: #e6a23c; background: rgba(54, 40, 18, 0.88); color: #f7c774; }",
      ".oemAlertDot {",
      "  width: 7px; height: 7px; border-radius: 50%; background: #ff6b60; box-shadow: 0 0 8px rgba(255, 107, 96, 0.85);",
      "}",
      ".oemBody {",
      "  flex: 1; overflow-y: auto; overflow-x: hidden; padding: 14px 18px 18px;",
      "  scrollbar-width: thin; scrollbar-color: rgba(230, 162, 60, 0.55) rgba(10, 14, 19, 0.9);",
      "}",
      ".oemBody::-webkit-scrollbar, .oemTabs::-webkit-scrollbar { width: 8px; height: 8px; }",
      ".oemBody::-webkit-scrollbar-track, .oemTabs::-webkit-scrollbar-track { background: rgba(10, 14, 19, 0.92); border-radius: 99px; }",
      ".oemBody::-webkit-scrollbar-thumb, .oemTabs::-webkit-scrollbar-thumb {",
      "  background: linear-gradient(180deg, rgba(230, 162, 60, 0.72), rgba(168, 112, 34, 0.72));",
      "  border-radius: 99px; border: 1px solid rgba(10, 14, 19, 0.85);",
      "}",
      ".oemNotice {",
      "  margin-bottom: 12px; padding: 9px 13px; border-radius: 10px; font-size: 12px;",
      "  background: rgba(24, 34, 46, 0.94); border: 1px solid rgba(230, 162, 60, 0.46); color: #f3e8d2;",
      "  display: flex; justify-content: space-between; align-items: center; gap: 10px;",
      "}",
      ".oemNotice.emerald { border-color: rgba(56, 201, 138, 0.55); background: rgba(14, 40, 32, 0.88); color: #d5f9e8; }",
      ".oemNotice.danger { border-color: rgba(224, 90, 79, 0.58); background: rgba(48, 18, 20, 0.88); color: #ffd7d3; }",
      ".oemCard {",
      "  padding: 13px 14px; border-radius: 12px; background: #121a24;",
      "  border: 1px solid rgba(186, 204, 224, 0.16);",
      "}",
      ".oemCard.amber { border-color: rgba(230, 162, 60, 0.46); background: linear-gradient(180deg, rgba(28, 24, 17, 0.95) 0%, #121a24 100%); }",
      ".oemCard.emerald { border-color: rgba(56, 201, 138, 0.44); background: linear-gradient(180deg, rgba(16, 33, 28, 0.92) 0%, #121a24 100%); }",
      ".oemCard.danger { border-color: rgba(224, 90, 79, 0.58); background: linear-gradient(180deg, rgba(44, 20, 22, 0.94) 0%, #151923 100%); }",
      ".oemSecLabel {",
      "  font: 700 10px/1 var(--font-mono); color: #e6a23c; letter-spacing: 0.12em; text-transform: uppercase; margin-bottom: 8px;",
      "}",
      ".oemShareRow {",
      "  display: grid; grid-template-columns: minmax(0, 1.5fr) repeat(3, minmax(0, 0.72fr)); gap: 10px; margin-bottom: 12px;",
      "}",
      ".oemMiniKpi {",
      "  padding: 10px 12px; border-radius: 10px; background: #141d28; border: 1px solid rgba(186, 204, 224, 0.14);",
      "}",
      ".oemMiniKpi .kl { font: 600 9px/1 var(--font-mono); color: #8c9bae; text-transform: uppercase; letter-spacing: 0.08em; }",
      ".oemMiniKpi .kv { margin-top: 5px; font: 700 17px/1.1 var(--font-mono); color: #eef2f6; font-variant-numeric: tabular-nums; }",
      ".oemMiniKpi .ks { margin-top: 4px; font: 500 11px/1.2 var(--font-ui); color: #9aa9ba; }",
      ".oemBarTrack {",
      "  position: relative; width: 100%; height: 10px; border-radius: 99px; background: rgba(10, 14, 19, 0.92);",
      "  border: 1px solid rgba(186, 204, 224, 0.15); overflow: hidden; margin-top: 7px;",
      "}",
      ".oemBarFill {",
      "  height: 100%; border-radius: 99px; transition: width 0.28s ease;",
      "  background: linear-gradient(90deg, #d9952f 0%, #38c98a 100%);",
      "}",
      ".oemBarFill.cyan { background: linear-gradient(90deg, #3c99c9 0%, #57e0ff 100%); }",
      ".oemBarFill.amber { background: linear-gradient(90deg, #c67d1b 0%, #f7c774 100%); }",
      ".oemGrid2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }",
      ".oemGrid4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }",
      ".oemGrid3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }",
      ".oemPoRow {",
      "  display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap;",
      "}",
      ".oemContractItem {",
      "  margin-top: 7px; padding: 8px 10px; border-radius: 9px;",
      "  background: rgba(12, 18, 25, 0.92); border: 1px solid rgba(186, 204, 224, 0.14);",
      "}",
      ".oemChipRow { display: flex; flex-wrap: wrap; gap: 5px; margin: 6px 0 8px; }",
      ".oemChip {",
      "  display: inline-flex; align-items: center; padding: 3px 7px; border-radius: 6px;",
      "  font: 600 10px/1.1 var(--font-mono); color: #b8c5d4; background: rgba(24, 34, 46, 0.92);",
      "  border: 1px solid rgba(186, 204, 224, 0.14);",
      "}",
      ".oemChip.pass { color: #6ef5b8; border-color: rgba(56, 201, 138, 0.42); background: rgba(16, 44, 34, 0.72); }",
      ".oemChip.fail { color: #f7c774; border-color: rgba(230, 162, 60, 0.42); background: rgba(48, 34, 15, 0.72); }",
      ".oemBtn {",
      "  display: inline-flex; align-items: center; justify-content: center; gap: 6px;",
      "  padding: 7px 12px; border-radius: 8px; border: 1px solid rgba(186, 204, 224, 0.22);",
      "  background: rgba(22, 31, 42, 0.94); color: #eef2f6; font: 600 11px/1.1 var(--font-ui);",
      "  transition: border-color 0.14s ease, background 0.14s ease, opacity 0.14s ease;",
      "}",
      ".oemBtn:hover:not(:disabled) { border-color: rgba(230, 162, 60, 0.60); background: rgba(32, 44, 58, 0.96); }",
      ".oemBtn.primary {",
      "  border-color: rgba(247, 199, 116, 0.72); background: linear-gradient(180deg, #e9a944 0%, #bd7e1f 100%);",
      "  color: #140f07; font-weight: 700;",
      "}",
      ".oemBtn.primary:hover:not(:disabled) { filter: brightness(1.07); }",
      ".oemBtn.emerald {",
      "  border-color: rgba(56, 201, 138, 0.62); background: rgba(22, 66, 48, 0.92); color: #8ff7c8; font-weight: 700;",
      "}",
      ".oemBtn:disabled { opacity: 0.46; cursor: not-allowed; }",
      ".oemAuditRow {",
      "  display: flex; justify-content: space-between; align-items: center; gap: 8px;",
      "  padding: 6px 8px; border-radius: 7px; background: rgba(13, 19, 27, 0.85);",
      "  border: 1px solid rgba(186, 204, 224, 0.10); font-size: 11px;",
      "}",
      ".oemTable { width: 100%; border-collapse: collapse; font-size: 12px; }",
      ".oemTable th, .oemTable td {",
      "  padding: 5px 8px; text-align: left; border-bottom: 1px solid rgba(186, 204, 224, 0.12);",
      "}",
      ".oemTable th { font: 600 10px/1 var(--font-mono); color: #8c9bae; text-transform: uppercase; letter-spacing: 0.08em; }",
      ".oemTable td.num { text-align: right; font-family: var(--font-mono); font-variant-numeric: tabular-nums; }",
      ".oemChartWrap {",
      "  padding: 12px 14px; border-radius: 12px; background: #101720;",
      "  border: 1px solid rgba(186, 204, 224, 0.16); margin-bottom: 12px;",
      "}",
      ".oemChartSvg { width: 100%; height: auto; display: block; }",
      ".oemLegend { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; font: 600 11px/1 var(--font-mono); }",
      ".oemLegendDot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 5px; }",
      ".oemLogList { display: flex; flex-direction: column; gap: 4px; margin-top: 8px; }",
      ".oemLogItem { font: 500 11px/1.3 var(--font-mono); color: #9fb0c2; padding: 5px 8px; border-radius: 6px; background: rgba(10, 15, 21, 0.72); border: 1px solid rgba(186, 204, 224, 0.08); }",
      ".orgChartWrap {",
      "  padding: 12px 14px; border-radius: 12px; background: linear-gradient(180deg, #101823 0%, #0c121a 100%);",
      "  border: 1px solid rgba(230, 162, 60, 0.34); margin-bottom: 12px;",
      "}",
      ".orgSvg { width: 100%; height: auto; display: block; user-select: none; }",
      ".orgSvgNode { cursor: pointer; }",
      ".orgSvgNode:hover rect.orgNodeBox { stroke-opacity: 1; filter: brightness(1.12); }",
      ".orgRoleStrip { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }",
      ".orgRolePill {",
      "  display: inline-flex; align-items: center; gap: 5px; padding: 5px 10px; border-radius: 8px;",
      "  border: 1px solid rgba(186, 204, 224, 0.16); background: rgba(16, 23, 33, 0.92);",
      "  color: #b4c2d1; font: 600 11px/1 var(--font-ui); cursor: pointer;",
      "  transition: border-color 0.14s ease, color 0.14s ease, background 0.14s ease;",
      "}",
      ".orgRolePill:hover { border-color: rgba(230, 162, 60, 0.54); color: #eef2f6; }",
      ".orgRolePill.selected { border-color: #f7c774; background: rgba(54, 40, 18, 0.9); color: #f7c774; }",
      ".orgRolePill.filled { border-color: rgba(56, 201, 138, 0.48); color: #8af4c4; }",
      ".orgRolePill.filled.selected { border-color: #f7c774; background: rgba(22, 52, 40, 0.92); color: #f7c774; }",
      ".orgCandCard {",
      "  display: flex; flex-direction: column; justify-content: space-between; gap: 8px;",
      "  padding: 12px 13px; border-radius: 11px; background: #121a24;",
      "  border: 1px solid rgba(186, 204, 224, 0.16);",
      "}",
      ".orgCandCard.seated { border-color: rgba(56, 201, 138, 0.58); background: linear-gradient(180deg, rgba(16, 40, 32, 0.92) 0%, #121a24 100%); }",
      ".orgCandCard.veteran { border-color: rgba(230, 162, 60, 0.42); }",
      ".orgShiftCard {",
      "  display: flex; flex-direction: column; justify-content: space-between; gap: 8px;",
      "  padding: 12px 13px; border-radius: 11px; background: #121a24;",
      "  border: 1px solid rgba(186, 204, 224, 0.16);",
      "}",
      ".orgShiftCard.active { border-color: rgba(56, 201, 138, 0.62); background: linear-gradient(180deg, rgba(16, 42, 34, 0.94) 0%, #121a24 100%); }",
      ".orgShiftCard.ready { border-color: rgba(230, 162, 60, 0.48); }",
      ".orgTabCount {",
      "  display: inline-flex; align-items: center; padding: 2px 6px; border-radius: 999px;",
      "  font: 700 9px/1 var(--font-mono); background: rgba(230, 162, 60, 0.22); color: #f7c774;",
      "  border: 1px solid rgba(230, 162, 60, 0.48);",
      "}",
      ".orgTabCount.full { background: rgba(56, 201, 138, 0.20); color: #6ef5b8; border-color: rgba(56, 201, 138, 0.48); }",
      "@media (max-width: 960px), (max-height: 460px) {",
      "  #oemModal { padding: 6px; }",
      "  .oemShell { width: calc(100vw - 12px); height: calc(100vh - 12px); border-radius: 11px; }",
      "  .oemHeader { padding: 8px 12px; gap: 6px; }",
      "  .oemTitle { font-size: 14px; }",
      "  .oemTabs { padding: 6px 12px; }",
      "  .oemTabBtn { padding: 5px 10px; font-size: 11px; }",
      "  .oemBody { padding: 10px 12px 12px; }",
      "  .oemShareRow, .oemGrid4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }",
      "  .oemGrid2, .oemGrid3 { grid-template-columns: minmax(0, 1fr); }",
      "}"
    ].join("\n");
    document.head.appendChild(styleEl);
  }

  function ensureModal() {
    injectStyles();
    if (modalEl && modalEl.parentNode) return modalEl;
    modalEl = document.createElement("div");
    modalEl.id = "oemModal";
    modalEl.className = "hidden";
    modalEl.innerHTML = [
      '<div class="oemShell" role="dialog" aria-modal="true" aria-label="OEM Contracts, Supply Chain, Quality Audits and P&L">',
      '  <div class="oemHeader">',
      '    <div>',
      '      <div class="oemEyebrow">Act 3+ Executive Operations War-Room</div>',
      '      <h2 class="oemTitle" id="oemModalTitle">Tier-1 OEM, Supply, P&amp;L &amp; Executive Org</h2>',
      '    </div>',
      '    <div class="oemTopRight">',
      '      <span class="oemPill emerald" id="oemHeadCash">Cash: $0</span>',
      '      <span class="oemPill cyan" id="oemHeadShare">Mkt Share: 2.0%</span>',
      '      <span class="oemPill amber" id="oemHeadShift">1-SHIFT</span>',
      '      <span class="oemPill amber" id="oemHeadCert">Cert: Shop Cal</span>',
      '      <button type="button" class="oemCloseBtn" id="oemBtnClose">Close [O]</button>',
      '    </div>',
      '  </div>',
      '  <div class="oemTabs">',
      '    <button type="button" class="oemTabBtn active" data-oem-tab="contracts">OEM Contracts</button>',
      '    <button type="button" class="oemTabBtn" data-oem-tab="supply" id="oemTabSupply">Supply &amp; Quality</button>',
      '    <button type="button" class="oemTabBtn" data-oem-tab="pnl">P&amp;L &amp; Credit</button>',
      '    <button type="button" class="oemTabBtn" data-oem-tab="org" id="oemTabOrg">Team &amp; Org</button>',
      '  </div>',
      '  <div class="oemBody" id="oemModalBody"></div>',
      '</div>'
    ].join("");

    document.body.appendChild(modalEl);

    modalEl.addEventListener("click", function (e) {
      if (e.target === modalEl) {
        close();
      }
    });
    document.getElementById("oemBtnClose").addEventListener("click", function () {
      close();
    });
    modalEl.querySelectorAll("[data-oem-tab]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const nextTab = btn.getAttribute("data-oem-tab");
        if (nextTab && nextTab !== activeTab) {
          activeTab = nextTab;
          notice = null;
          playSfx("sfx_ui_click");
          render();
          const body = document.getElementById("oemModalBody");
          if (body) body.scrollTop = 0;
        }
      });
    });

    return modalEl;
  }

  function buildPnlSvgChart(pnlHistory) {
    const data = Array.isArray(pnlHistory) && pnlHistory.length > 0 ? pnlHistory : [];
    const W = 820;
    const H = 186;
    const padL = 62;
    const padR = 18;
    const padT = 14;
    const padB = 26;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    let maxVal = 1000;
    let minVal = 0;
    for (let i = 0; i < data.length; i++) {
      const d = data[i];
      if (d.revenue > maxVal) maxVal = d.revenue;
      if (d.cogs > maxVal) maxVal = d.cogs;
      if (d.ebitda > maxVal) maxVal = d.ebitda;
      if (d.ebitda < minVal) minVal = d.ebitda;
    }
    const yMax = Math.ceil((maxVal * 1.15) / 500) * 500;
    const yMin = minVal < 0 ? Math.floor((minVal * 1.15) / 500) * 500 : 0;
    const spanY = Math.max(100, yMax - yMin);

    function xAt(idx) {
      if (data.length <= 1) return padL + plotW * 0.5;
      return padL + (idx / (data.length - 1)) * plotW;
    }
    function yAt(v) {
      return padT + plotH - ((v - yMin) / spanY) * plotH;
    }

    const gridLines = [];
    const steps = 4;
    for (let s = 0; s <= steps; s++) {
      const val = yMin + (spanY * s) / steps;
      const y = yAt(val).toFixed(1);
      gridLines.push(
        '<line x1="' + padL + '" y1="' + y + '" x2="' + (W - padR) + '" y2="' + y + '" stroke="rgba(186,204,224,0.12)" stroke-dasharray="3 4"/>' +
        '<text x="' + (padL - 8) + '" y="' + (Number(y) + 4).toFixed(1) + '" text-anchor="end" fill="#8293a6" font-size="10" font-family="IBM Plex Mono, monospace">' + esc(fmtCompactUsd(val)) + '</text>'
      );
    }

    const revPts = [];
    const cogsPts = [];
    const ebitdaPts = [];
    const xLabels = [];
    const dots = [];

    for (let i = 0; i < data.length; i++) {
      const x = xAt(i);
      const ry = yAt(data[i].revenue || 0);
      const cy = yAt(data[i].cogs || 0);
      const ey = yAt(data[i].ebitda || 0);
      revPts.push(x.toFixed(1) + "," + ry.toFixed(1));
      cogsPts.push(x.toFixed(1) + "," + cy.toFixed(1));
      ebitdaPts.push(x.toFixed(1) + "," + ey.toFixed(1));

      if (i === 0 || i === data.length - 1 || i % Math.max(1, Math.floor(data.length / 6)) === 0) {
        xLabels.push(
          '<text x="' + x.toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle" fill="#8293a6" font-size="10" font-family="IBM Plex Mono, monospace">' + esc(data[i].label || ("P" + (i + 1))) + '</text>'
        );
      }
      dots.push(
        '<circle cx="' + x.toFixed(1) + '" cy="' + ry.toFixed(1) + '" r="3.2" fill="#38c98a"/>' +
        '<circle cx="' + x.toFixed(1) + '" cy="' + cy.toFixed(1) + '" r="2.8" fill="#e6a23c"/>' +
        '<circle cx="' + x.toFixed(1) + '" cy="' + ey.toFixed(1) + '" r="3.2" fill="#57bce8"/>'
      );
    }

    const baseY = yAt(0).toFixed(1);
    const revArea = data.length >= 2
      ? '<polygon points="' + padL + ',' + baseY + ' ' + revPts.join(" ") + ' ' + xAt(data.length - 1).toFixed(1) + ',' + baseY + '" fill="url(#oemRevGrad)"/>'
      : "";
    const ebitdaArea = data.length >= 2
      ? '<polygon points="' + padL + ',' + baseY + ' ' + ebitdaPts.join(" ") + ' ' + xAt(data.length - 1).toFixed(1) + ',' + baseY + '" fill="url(#oemEbitdaGrad)"/>'
      : "";

    return [
      '<svg class="oemChartSvg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Live Revenue, COGS, and EBITDA Trend Chart">',
      '  <defs>',
      '    <linearGradient id="oemRevGrad" x1="0" y1="0" x2="0" y2="1">',
      '      <stop offset="0%" stop-color="#38c98a" stop-opacity="0.26"/>',
      '      <stop offset="100%" stop-color="#38c98a" stop-opacity="0.01"/>',
      '    </linearGradient>',
      '    <linearGradient id="oemEbitdaGrad" x1="0" y1="0" x2="0" y2="1">',
      '      <stop offset="0%" stop-color="#57bce8" stop-opacity="0.22"/>',
      '      <stop offset="100%" stop-color="#57bce8" stop-opacity="0.01"/>',
      '    </linearGradient>',
      '  </defs>',
      gridLines.join(""),
      revArea,
      ebitdaArea,
      '<polyline fill="none" stroke="#38c98a" stroke-width="2.6" stroke-linejoin="round" points="' + revPts.join(" ") + '"/>',
      '<polyline fill="none" stroke="#e6a23c" stroke-width="2.2" stroke-linejoin="round" stroke-dasharray="6 3" points="' + cogsPts.join(" ") + '"/>',
      '<polyline fill="none" stroke="#57bce8" stroke-width="2.6" stroke-linejoin="round" points="' + ebitdaPts.join(" ") + '"/>',
      dots.join(""),
      xLabels.join(""),
      '</svg>'
    ].join("");
  }

  function renderContractsTab(OEM, oemState, factoryState, simState, summary) {
    const m = summary.metrics;
    const sharePct = summary.tier1MarketSharePct;
    const shareBarW = Math.min(100, Math.round((sharePct / 30) * 100));
    const genName = m.productGen === 3 ? "Gen 3 EV Smart Manifold" : m.productGen === 2 ? "Gen 2 Dual-Stage Pro" : "Gen 1 ThermoLock-82";

    let html = "";
    html += '<div class="oemShareRow">';
    html += '  <div class="oemCard amber">';
    html += '    <div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px;">';
    html += '      <span class="oemSecLabel" style="margin:0;">Tier-1 Automotive Market Share</span>';
    html += '      <span style="font:700 18px/1 var(--font-mono);color:#6ef5b8;" id="oemLiveShareVal">' + sharePct.toFixed(1) + '%</span>';
    html += '    </div>';
    html += '    <div class="oemBarTrack"><div class="oemBarFill" id="oemLiveShareBar" style="width:' + shareBarW + '%;"></div></div>';
    html += '    <div style="display:flex;justify-content:space-between;margin-top:5px;font:500 10px/1 var(--font-mono);color:#9aa9ba;">';
    html += '      <span>Completed POs: ' + oemState.completedContracts.length + '</span>';
    html += '      <span>Target: 25.0% Global Tier-1 Leader</span>';
    html += '    </div>';
    html += '  </div>';
    html += '  <div class="oemMiniKpi"><div class="kl">Active Floor SKU</div><div class="kv" style="font-size:14px;color:#7ee3ff;">Gen ' + m.productGen + '</div><div class="ks">' + esc(genName) + '</div></div>';
    html += '  <div class="oemMiniKpi"><div class="kl">Live Plant OEE</div><div class="kv" style="color:' + (m.oeePct >= 75 ? "#6ef5b8" : "#f7c774") + ';" id="oemLiveOeeVal">' + m.oeePct.toFixed(1) + '%</div><div class="ks">Defect Rate: ' + m.scrapRatePct.toFixed(2) + '%</div></div>';
    html += '  <div class="oemMiniKpi"><div class="kl">Quality Tier</div><div class="kv" style="font-size:14px;color:#f7c774;">' + esc(summary.cert.short) + '</div><div class="ks">Leak Testers: ' + m.leakTesterCount + '</div></div>';
    html += '</div>';

    // Active PO Progress Banner driven by real 3D factory belt output
    const ac = oemState.activeContract;
    if (ac) {
      const oem = OEM.getOemById(ac.oemId);
      const pct = Math.min(100, Math.round((ac.shipped / Math.max(1, ac.qty)) * 100));
      const genMismatch = m.productGen < ac.minGen;
      const effUnitPrice = OEM.getEffectiveContractPrice ? OEM.getEffectiveContractPrice(ac.unitPrice, simState) : ac.unitPrice;
      const poValue = ac.qty * effUnitPrice;
      html += '<div class="oemCard ' + (genMismatch ? "danger" : "emerald") + '" style="margin-bottom:12px;">';
      html += '  <div class="oemPoRow">';
      html += '    <div>';
      html += '      <div class="oemSecLabel" style="margin-bottom:4px;color:' + (genMismatch ? "#ff9c94" : "#6ef5b8") + ';">Active Purchase Order (Live 3D Conveyor Fulfillment)</div>';
      html += '      <div style="font:700 16px/1.2 var(--font-ui);color:#eef2f6;">' + esc(oem.name) + ' (' + esc(oem.hq) + ') | ' + esc(ac.title) + '</div>';
      html += '    </div>';
      html += '    <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">';
      html += '      <span class="oemPill emerald">$' + effUnitPrice.toFixed(0) + '/unit' + (summary.oemPriceBoostPct > 0 ? (" (+" + summary.oemPriceBoostPct + "%)") : "") + '</span>';
      html += '      <span class="oemPill amber">Net-' + ac.netDays + '</span>';
      html += '      <span class="oemPill cyan">PO Value: ' + fmtUsd(poValue) + '</span>';
      html += '      <span class="oemPill">+' + ac.marketShareGain.toFixed(1) + '% Mkt Share</span>';
      html += '    </div>';
      html += '  </div>';
      html += '  <div style="display:flex;justify-content:space-between;align-items:center;margin-top:9px;font:600 12px/1 var(--font-mono);color:#d7e3f0;">';
      html += '    <span id="oemLivePoText">Shipped from 3D Palletizers: ' + ac.shipped.toLocaleString() + ' / ' + ac.qty.toLocaleString() + ' units (' + pct + '%)</span>';
      html += '    <span>' + (genMismatch ? "PAUSED: Switch Factory Floor R&D SKU to Gen " + ac.minGen + "+" : (ac.kaizenBonusPct > 0 ? "Kaizen Bonus +" + Math.round(ac.kaizenBonusPct * 100) + "% active above " + (ac.minOee + 5) + "% OEE" : "Live Palletizer Feed Active")) + '</span>';
      html += '  </div>';
      html += '  <div class="oemBarTrack" style="height:12px;"><div class="oemBarFill" id="oemLivePoBar" style="width:' + pct + '%;"></div></div>';
      html += '</div>';
    } else {
      html += '<div class="oemCard amber" style="margin-bottom:12px;">';
      html += '  <div class="oemSecLabel" style="margin-bottom:4px;">No Active OEM Purchase Order</div>';
      html += '  <div style="font-size:13px;color:#d2dde8;">Factory output is currently selling on aftermarket spot ($' + summary.unitAsp + '/unit). Accept a Tier-1 OEM contract below to lock higher ASPs and climb Tier-1 Market Share.</div>';
      html += '</div>';
    }

    // 4 Global Tier-1 OEM Cards
    html += '<div class="oemGrid2">';
    for (let i = 0; i < OEM.OEMS.length; i++) {
      const oem = OEM.OEMS[i];
      const rel = oemState.oemRelations[oem.id] || oem.initialRel;
      const shippedTotal = oemState.oemShipped[oem.id] || 0;
      const contracts = OEM.OEM_CONTRACTS.filter(function (c) { return c.oemId === oem.id; });

      html += '<div class="oemCard">';
      html += '  <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;">';
      html += '    <div>';
      html += '      <div style="font:700 15px/1.2 var(--font-ui);color:#eef2f6;">' + esc(oem.name) + '</div>';
      html += '      <div style="font:500 11px/1.3 var(--font-mono);color:#8fa1b5;margin-top:2px;">' + esc(oem.hq) + ' | ' + esc(oem.contact) + '</div>';
      html += '    </div>';
      html += '    <span class="oemPill" style="border-color:' + oem.accent + '66;color:' + oem.accent + ';">Rel ' + rel + '/100</span>';
      html += '  </div>';
      html += '  <div class="oemBarTrack" style="height:6px;margin-top:6px;"><div class="oemBarFill cyan" style="width:' + Math.min(100, rel) + '%;"></div></div>';
      html += '  <div style="display:flex;justify-content:space-between;margin-top:4px;font:500 10px/1.2 var(--font-mono);color:#8697aa;">';
      html += '    <span>' + esc(oem.tagline) + '</span>';
      html += '    <span style="white-space:nowrap;">Shipped: ' + shippedTotal.toLocaleString() + '</span>';
      html += '  </div>';

      for (let cIdx = 0; cIdx < contracts.length; cIdx++) {
        const c = contracts[cIdx];
        const check = OEM.evaluateContractEligibility(oemState, c.id, factoryState);
        const isCurrent = ac && ac.id === c.id;
        const reqCert = OEM.CERT_MAP[c.certReq];
        const certOk = OEM.getCertRank(oemState.certId) >= reqCert.rank;
        const genOk = m.productGen >= c.minGen;
        const oeeOk = m.oeePct >= c.minOee;
        const defOk = m.scrapRatePct <= c.maxDefectPct;

        const effCPrice = OEM.getEffectiveContractPrice ? OEM.getEffectiveContractPrice(c.unitPrice, simState) : c.unitPrice;
        html += '<div class="oemContractItem">';
        html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">';
        html += '    <div style="font:700 12px/1.2 var(--font-ui);color:#eef2f6;">' + esc(c.title) + '</div>';
        html += '    <div style="font:700 12px/1 var(--font-mono);color:#6ef5b8;white-space:nowrap;">$' + effCPrice.toFixed(0) + '/u x ' + c.qty + '</div>';
        html += '  </div>';
        html += '  <div class="oemChipRow">';
        html += '    <span class="oemChip ' + (genOk ? "pass" : "fail") + '">Gen ' + c.minGen + '+</span>';
        html += '    <span class="oemChip ' + (certOk ? "pass" : "fail") + '">' + esc(reqCert.short) + '</span>';
        html += '    <span class="oemChip ' + (oeeOk ? "pass" : "fail") + '">OEE >= ' + c.minOee + '%</span>';
        html += '    <span class="oemChip ' + (defOk ? "pass" : "fail") + '">Defect <= ' + c.maxDefectPct.toFixed(1) + '%</span>';
        html += '    <span class="oemChip">Net-' + c.netDays + '</span>';
        if (c.kaizenBonusPct > 0) {
          html += '    <span class="oemChip pass">Kaizen +' + Math.round(c.kaizenBonusPct * 100) + '%</span>';
        }
        html += '    <span class="oemChip">+' + c.marketShareGain.toFixed(1) + '% Share</span>';
        html += '  </div>';
        html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">';
        html += '    <span style="font:500 11px/1.2 var(--font-ui);color:#9aa9ba;">' + (isCurrent ? "Active on factory floor" : (check.eligible ? "Qualified for immediate award" : esc(check.reasons[0]))) + '</span>';
        html += '    <button type="button" class="oemBtn ' + (isCurrent ? "emerald" : (check.eligible ? "primary" : "")) + '" data-accept-po="' + esc(c.id) + '"' + (isCurrent || !check.eligible ? " disabled" : "") + '>' + (isCurrent ? "Active PO" : (check.eligible ? "Accept PO" : "Locked")) + '</button>';
        html += '  </div>';
        html += '</div>';
      }
      html += '</div>';
    }
    html += '</div>';

    if (oemState.recentEvents && oemState.recentEvents.length > 0) {
      html += '<div class="oemCard" style="margin-top:12px;">';
      html += '  <div class="oemSecLabel" style="margin-bottom:4px;">Recent Commercial Operations Log</div>';
      html += '  <div class="oemLogList">';
      for (let eIdx = 0; eIdx < Math.min(4, oemState.recentEvents.length); eIdx++) {
        html += '    <div class="oemLogItem">' + esc(oemState.recentEvents[eIdx]) + '</div>';
      }
      html += '  </div>';
      html += '</div>';
    }

    return html;
  }

  function renderSupplyQualityTab(OEM, oemState, factoryState, simState, summary) {
    const sup = summary.supplier;
    const m = summary.metrics;
    const effBuf = summary.effectiveBufferMax || sup.bufferMax;
    const stockPct = Math.min(100, Math.round((oemState.billetStock / Math.max(1, effBuf)) * 100));
    const daysCover = Math.max(1, Math.round(oemState.billetStock / Math.max(18, Math.round((m.unitsPerHour || 30) * 0.6))));

    let html = '<div class="oemGrid2">';

    // LEFT COLUMN: Raw Material Supply Chain & Disruptions
    html += '<div style="display:flex;flex-direction:column;gap:12px;">';

    // Billet Safety Stock Status
    html += '<div class="oemCard">';
    html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">';
    html += '    <div>';
    html += '      <div class="oemSecLabel" style="margin-bottom:4px;">6061-T6 Aluminum Billet &amp; Wax Buffer</div>';
    html += '      <div style="font:700 14px/1.2 var(--font-ui);color:#eef2f6;">' + esc(sup.name) + '</div>';
    html += '    </div>';
    html += '    <button type="button" class="oemBtn" data-replenish-stock="1">Replenish +' + sup.replenishLot + ' Kits</button>';
    html += '  </div>';
    html += '  <div class="oemBarTrack" style="height:10px;"><div class="oemBarFill amber" id="oemLiveStockBar" style="width:' + stockPct + '%;"></div></div>';
    html += '  <div style="display:flex;justify-content:space-between;margin-top:6px;font:600 11px/1.2 var(--font-mono);color:#c2d0de;flex-wrap:wrap;gap:6px;">';
    html += '    <span id="oemLiveStockText">' + oemState.billetStock.toLocaleString() + ' / ' + effBuf.toLocaleString() + ' kits (' + daysCover + 'd cover)</span>';
    html += '    <span>Unit COGS: $' + summary.unitCogs.toFixed(2) + (summary.cogsDiscountOrgPct > 0 ? (" (VP SCM -" + summary.cogsDiscountOrgPct + "%)") : (" (-" + Math.round(sup.cogsDiscount * 100) + "%)")) + '</span>';
    html += '  </div>';
    html += '</div>';

    // Active Supply-Chain Disruption Card
    if (oemState.activeShock) {
      const sh = oemState.activeShock;
      const effPenPct = Math.round((summary.effectiveShockPenaltyPct || sh.cogsPenaltyPct || 0) * 100);
      html += '<div class="oemCard danger">';
      html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">';
      html += '    <div class="oemSecLabel" style="margin:0;color:#ff9c94;">Active Supply-Chain Disruption</div>';
      html += '    <span class="oemPill danger">+' + effPenPct + '% COGS' + (summary.shockShieldActive ? " (VP SCM Halved)" : "") + '</span>';
      html += '  </div>';
      html += '  <div style="font:700 15px/1.25 var(--font-ui);color:#fff2f0;margin-top:6px;">' + esc(sh.title) + '</div>';
      html += '  <div style="font-size:12px;color:#e6c4c0;margin:5px 0 10px;">' + esc(sh.summary) + '</div>';
      html += '  <div style="display:flex;flex-direction:column;gap:7px;">';
      for (let o = 0; o < sh.options.length; o++) {
        const opt = OEM.getEffectiveShockOption ? OEM.getEffectiveShockOption(sh.options[o], simState) : sh.options[o];
        const cantAffordCash = opt.costUsd > 0 && simState && simState.cash < opt.costUsd;
        const cantAffordStock = opt.stockDelta < 0 && oemState.billetStock < Math.abs(opt.stockDelta);
        const disabled = cantAffordCash || cantAffordStock;
        const costTag = opt.costUsd > 0 ? ("-$" + opt.costUsd.toLocaleString()) : (opt.stockDelta < 0 ? (opt.stockDelta + " stock") : "$0");
        const bonusTag = opt.stockDelta > 0 ? (" | +" + opt.stockDelta + " stock") : "";
        html += '    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:7px 9px;border-radius:8px;background:rgba(15,19,26,0.88);border:1px solid rgba(224,90,79,0.28);">';
        html += '      <div>';
        html += '        <div style="font:700 12px/1.2 var(--font-ui);color:#eef2f6;">' + esc(opt.label) + '</div>';
        html += '        <div style="font:500 10px/1.2 var(--font-mono);color:#c2d0de;margin-top:2px;">' + esc(costTag + bonusTag) + '</div>';
        html += '      </div>';
        html += '      <button type="button" class="oemBtn primary" data-resolve-shock="' + esc(opt.id) + '"' + (disabled ? " disabled" : "") + '>Execute</button>';
        html += '    </div>';
      }
      html += '  </div>';
      html += '</div>';
    } else {
      html += '<div class="oemCard emerald">';
      html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">';
      html += '    <div>';
      html += '      <div class="oemSecLabel" style="margin-bottom:3px;color:#6ef5b8;">Supply Chain Status: Nominal</div>';
      html += '      <div style="font-size:12px;color:#cde9dc;">Inbound billet &amp; wax shipments on schedule. Disruptions resolved: ' + (oemState.shocksResolved || 0) + '.</div>';
      html += '    </div>';
      html += '    <button type="button" class="oemBtn" data-trigger-shock="1">Run Disruption Drill</button>';
      html += '  </div>';
      html += '</div>';
    }

    // 3 Supplier Tier Cards
    html += '<div class="oemCard">';
    html += '  <div class="oemSecLabel">Raw Material Supplier Contracts</div>';
    html += '  <div style="display:flex;flex-direction:column;gap:8px;">';
    for (let s = 0; s < OEM.SUPPLIERS.length; s++) {
      const item = OEM.SUPPLIERS[s];
      const isCurrent = oemState.supplierId === item.id;
      const reqCert = OEM.CERT_MAP[item.certReq];
      const certOk = OEM.getCertRank(oemState.certId) >= reqCert.rank;
      const volOk = oemState.totalUnitsShipped >= item.minShipped;
      const cashOk = !simState || simState.cash >= item.setupFee;
      const canSwitch = !isCurrent && certOk && volOk && cashOk;

      html += '    <div style="padding:9px 11px;border-radius:9px;background:rgba(12,18,25,0.92);border:1px solid ' + (isCurrent ? "rgba(56,201,138,0.52)" : "rgba(186,204,224,0.14)") + ';">';
      html += '      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">';
      html += '        <div>';
      html += '          <div style="font:700 13px/1.2 var(--font-ui);color:#eef2f6;">' + esc(item.name) + '</div>';
      html += '          <div style="font:500 11px/1.2 var(--font-mono);color:#9aa9ba;margin-top:2px;">' + esc(item.terms) + ' | Buffer ' + item.bufferMax.toLocaleString() + ' | ' + item.reliabilityPct + '% OTIF</div>';
      html += '        </div>';
      html += '        <span class="oemPill ' + (item.cogsDiscount > 0 ? "emerald" : "") + '">' + (item.cogsDiscount > 0 ? ("-" + Math.round(item.cogsDiscount * 100) + "% COGS") : "Spot COGS") + '</span>';
      html += '      </div>';
      html += '      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:7px;flex-wrap:wrap;">';
      html += '        <span style="font:500 11px/1.2 var(--font-ui);color:#9aa9ba;">' + (isCurrent ? "Active supply allocation" : (!certOk ? ("Needs " + reqCert.short) : (!volOk ? ("Ship " + item.minShipped + "+ units (" + oemState.totalUnitsShipped + " done)") : (item.setupFee > 0 ? ("Retainer: $" + item.setupFee.toLocaleString()) : "No retainer")))) + '</span>';
      html += '        <button type="button" class="oemBtn ' + (isCurrent ? "emerald" : (canSwitch ? "primary" : "")) + '" data-select-supplier="' + esc(item.id) + '"' + (isCurrent || !canSwitch ? " disabled" : "") + '>' + (isCurrent ? "Active" : "Switch Contract") + '</button>';
      html += '      </div>';
      html += '    </div>';
    }
    html += '  </div>';
    html += '</div>';

    html += '</div>'; // end Left Column

    // RIGHT COLUMN: Quality Certification Ladder (Live Factory Audits)
    html += '<div style="display:flex;flex-direction:column;gap:10px;">';
    html += '<div class="oemCard">';
    html += '  <div class="oemSecLabel">Live Plant Audit Telemetry (from 3D Factory Floor)</div>';
    html += '  <div class="oemGrid4" style="margin-bottom:0;">';
    html += '    <div class="oemMiniKpi"><div class="kl">OEE</div><div class="kv" style="font-size:14px;color:#6ef5b8;">' + m.oeePct.toFixed(1) + '%</div></div>';
    html += '    <div class="oemMiniKpi"><div class="kl">Leak Testers</div><div class="kv" style="font-size:14px;color:#7ee3ff;">' + m.leakTesterCount + '</div></div>';
    html += '    <div class="oemMiniKpi"><div class="kl">Defect Rate</div><div class="kv" style="font-size:14px;color:#f7c774;">' + m.scrapRatePct.toFixed(2) + '%</div></div>';
    html += '    <div class="oemMiniKpi"><div class="kl">Robotics</div><div class="kv" style="font-size:14px;">Tier ' + m.maxRoboticsTier + '</div></div>';
    html += '  </div>';
    html += '</div>';

    for (let c = 0; c < OEM.CERTIFICATIONS.length; c++) {
      const cert = OEM.CERTIFICATIONS[c];
      const audit = OEM.evaluateCertificationAudit(oemState, cert.id, factoryState, simState);
      const isDone = audit.alreadyCertified;
      const effFee = typeof audit.effectiveAuditFee === "number" ? audit.effectiveAuditFee : cert.auditFee;
      const canAudit = !isDone && audit.allPassed && (!simState || simState.cash >= effFee);
      const cardTone = isDone ? "emerald" : (audit.allPassed ? "amber" : "");

      html += '<div class="oemCard ' + cardTone + '">';
      html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:nowrap;">';
      html += '    <div style="min-width:0;flex:1;">';
      html += '      <div style="font:700 14px/1.2 var(--font-ui);color:#eef2f6;">' + esc(cert.name) + '</div>';
      html += '      <div style="font:500 11px/1.25 var(--font-ui);color:#9aa9ba;margin-top:2px;">' + esc(cert.summary) + '</div>';
      html += '    </div>';
      if (isDone) {
        html += '    <span class="oemPill emerald" style="flex-shrink:0;">CERTIFIED</span>';
      } else {
        const discTag = audit.auditDiscountPct > 0 && effFee > 0 ? (" (-" + audit.auditDiscountPct + "%)") : "";
        html += '    <button type="button" class="oemBtn ' + (canAudit ? "primary" : "") + '" style="flex-shrink:0;white-space:nowrap;" data-run-audit="' + esc(cert.id) + '"' + (canAudit ? "" : " disabled") + '>Run Audit ($' + effFee.toLocaleString() + discTag + ')</button>';
      }
      html += '  </div>';

      if (!isDone) {
        html += '  <div style="display:flex;flex-direction:column;gap:5px;margin-top:8px;">';
        for (let k = 0; k < audit.checks.length; k++) {
          const chk = audit.checks[k];
          html += '    <div class="oemAuditRow">';
          html += '      <span style="color:#cad6e3;">' + esc(chk.label) + '</span>';
          html += '      <span style="display:flex;align-items:center;gap:7px;font-family:var(--font-mono);">';
          html += '        <span style="color:#92a4b8;">' + esc(chk.current) + ' / ' + esc(chk.target) + '</span>';
          html += '        <span class="oemChip ' + (chk.passed ? "pass" : "fail") + '">' + (chk.passed ? "PASS" : "FAIL") + '</span>';
          html += '      </span>';
          html += '    </div>';
        }
        html += '  </div>';
      }
      html += '</div>';
    }

    html += '</div>'; // end Right Column
    html += '</div>'; // end Grid2
    return html;
  }

  function buildOrgChartSvg(ORG, orgState, mods, headcount, summary) {
    const W = 980;
    const H = 224;
    const roles = ORG.ORG_ROLES;
    const selectedId = orgState.selectedRoleId || roles[0].id;

    // Top CEO root node
    const ceoW = 340;
    const ceoH = 54;
    const ceoX = (W - ceoW) * 0.5;
    const ceoY = 10;

    // 6 executive role cards along the leadership row
    const colW = 152;
    const colGap = 10;
    const totalRowW = roles.length * colW + (roles.length - 1) * colGap;
    const startX = (W - totalRowW) * 0.5;
    const rowY = 92;
    const rowH = 82;
    const busY = 78;

    let lines = "";
    // Trunk from CEO to bus
    lines += '<line x1="' + (W * 0.5) + '" y1="' + (ceoY + ceoH) + '" x2="' + (W * 0.5) + '" y2="' + busY + '" stroke="rgba(230,162,60,0.65)" stroke-width="2"/>';
    const firstCx = startX + colW * 0.5;
    const lastCx = startX + (roles.length - 1) * (colW + colGap) + colW * 0.5;
    lines += '<line x1="' + firstCx + '" y1="' + busY + '" x2="' + lastCx + '" y2="' + busY + '" stroke="rgba(186,204,224,0.34)" stroke-width="2"/>';

    let nodes = "";
    for (let i = 0; i < roles.length; i++) {
      const role = roles[i];
      const x = startX + i * (colW + colGap);
      const cx = x + colW * 0.5;
      const seated = ORG.getSeatedCandidate(orgState, role.id);
      const isSelected = selectedId === role.id;
      const strokeCol = isSelected ? "#f7c774" : (seated ? "#38c98a" : "rgba(230,162,60,0.45)");
      const strokeW = isSelected ? "2.4" : "1.4";
      const dash = seated ? "" : ' stroke-dasharray="4 3"';
      const fillCol = isSelected
        ? (seated ? "#143528" : "#2b2113")
        : (seated ? "#102820" : "#111822");

      lines += '<line x1="' + cx + '" y1="' + busY + '" x2="' + cx + '" y2="' + rowY + '" stroke="' + (seated ? "rgba(56,201,138,0.65)" : "rgba(186,204,224,0.28)") + '" stroke-width="1.8"/>';
      lines += '<line x1="' + cx + '" y1="' + (rowY + rowH) + '" x2="' + cx + '" y2="188" stroke="rgba(87,188,232,0.28)" stroke-width="1.4" stroke-dasharray="3 3"/>';

      const badgeText = seated ? seated.statBadges[0] : "OPEN SEAT";
      const subText = seated ? seated.name : (role.svgHint || role.impactHint.split("|")[0].trim());
      const footText = seated ? (fmtCompactUsd(seated.salaryMonthlyUsd) + "/mo") : "Click to Hire";

      nodes += '<g class="orgSvgNode" data-select-role="' + esc(role.id) + '" role="button" tabindex="0" aria-label="' + esc(role.title) + '">';
      nodes += '  <rect class="orgNodeBox" x="' + x + '" y="' + rowY + '" width="' + colW + '" height="' + rowH + '" rx="9" fill="' + fillCol + '" stroke="' + strokeCol + '" stroke-width="' + strokeW + '"' + dash + '/>';
      nodes += '  <text x="' + (x + 10) + '" y="' + (rowY + 18) + '" fill="' + (isSelected ? "#f7c774" : role.accent) + '" font-size="10" font-weight="700" font-family="IBM Plex Mono, monospace">' + esc(role.code + " | " + role.shortTitle) + '</text>';
      nodes += '  <text x="' + (x + 10) + '" y="' + (rowY + 38) + '" fill="#eef2f6" font-size="12" font-weight="700" font-family="Space Grotesk, sans-serif">' + esc(subText.length > 18 ? subText.slice(0, 17) + "." : subText) + '</text>';
      nodes += '  <text x="' + (x + 10) + '" y="' + (rowY + 56) + '" fill="' + (seated ? "#6ef5b8" : "#e6a23c") + '" font-size="10" font-weight="700" font-family="IBM Plex Mono, monospace">' + esc(badgeText.length > 20 ? badgeText.slice(0, 19) + "." : badgeText) + '</text>';
      nodes += '  <text x="' + (x + 10) + '" y="' + (rowY + 72) + '" fill="#8ea0b4" font-size="10" font-family="IBM Plex Mono, monospace">' + esc(footText) + '</text>';
      nodes += '</g>';
    }

    // Bottom Shift 1/2/3 Operations Bar
    const shiftBarY = 188;
    const shiftBarH = 30;
    const segW = Math.floor((totalRowW - 12) / 3);
    let shiftSegs = "";
    const shiftLabels = [
      { n: 1, txt: "SHIFT 1 DAY | 06:00-14:30 | 1.00x" },
      { n: 2, txt: "SHIFT 2 SWING | 14:30-23:00 | 1.85x" },
      { n: 3, txt: "SHIFT 3 NIGHT 24/7 | 23:00-06:00 | 2.65x" }
    ];
    for (let s = 0; s < 3; s++) {
      const sx = startX + s * (segW + 6);
      const active = mods.activeShifts >= shiftLabels[s].n;
      const unlocked = mods.unlockedShifts >= shiftLabels[s].n;
      const fill = active ? "#123428" : (unlocked ? "#1a2431" : "#0f151e");
      const stroke = active ? "#38c98a" : (unlocked ? "rgba(230,162,60,0.45)" : "rgba(186,204,224,0.18)");
      const txtCol = active ? "#7ef5be" : (unlocked ? "#d2dde8" : "#6f8094");
      shiftSegs += '<rect x="' + sx + '" y="' + shiftBarY + '" width="' + segW + '" height="' + shiftBarH + '" rx="7" fill="' + fill + '" stroke="' + stroke + '" stroke-width="1.3"/>';
      shiftSegs += '<text x="' + (sx + segW * 0.5) + '" y="' + (shiftBarY + 19) + '" text-anchor="middle" fill="' + txtCol + '" font-size="10.5" font-weight="700" font-family="IBM Plex Mono, monospace">' + shiftLabels[s].txt + '</text>';
    }

    const ceoSub = mods.filledCount + "/6 Execs | " + headcount.totalHeadcount + " Total Staff | " + fmtCompactUsd(summary.monthlyPayrollUsd) + "/mo Payroll";

    return [
      '<svg class="orgSvg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Interactive Tier-1 Factory Organization Chart">',
      lines,
      '  <rect x="' + ceoX + '" y="' + ceoY + '" width="' + ceoW + '" height="' + ceoH + '" rx="10" fill="#1b2431" stroke="#e6a23c" stroke-width="1.8"/>',
      '  <text x="' + (W * 0.5) + '" y="' + (ceoY + 21) + '" text-anchor="middle" fill="#f7c774" font-size="11" font-weight="700" font-family="IBM Plex Mono, monospace">FOUNDER / CEO  |  ' + esc(mods.shiftCode) + '</text>',
      '  <text x="' + (W * 0.5) + '" y="' + (ceoY + 41) + '" text-anchor="middle" fill="#eef2f6" font-size="12" font-weight="600" font-family="IBM Plex Mono, monospace">' + esc(ceoSub) + '</text>',
      nodes,
      shiftSegs,
      '</svg>'
    ].join("");
  }

  function renderTeamOrgTab(OEM, ORG, oemState, factoryState, simState, summary) {
    const orgState = ORG.ensureOrgState(simState);
    const mods = ORG.getOrgModifiers(orgState);
    const headcount = ORG.computeOrgHeadcount(orgState, factoryState, simState);
    const selectedRole = ORG.getRoleById(orgState.selectedRoleId) || ORG.ORG_ROLES[0];
    const seatedCand = ORG.getSeatedCandidate(orgState, selectedRole.id);

    let html = "";

    // Top Org Telemetry Strip
    html += '<div class="oemGrid4">';
    html += '  <div class="oemMiniKpi"><div class="kl">Leadership Roster</div><div class="kv" style="color:' + (mods.vacantCount === 0 ? "#6ef5b8" : "#f7c774") + ';" id="orgLiveRoster">' + mods.filledCount + ' / ' + mods.totalRoles + ' Seated</div><div class="ks">' + (mods.vacantCount > 0 ? (mods.vacantCount + " key seats open") : "Full Tier-1 Executive Bench") + '</div></div>';
    html += '  <div class="oemMiniKpi"><div class="kl">Active Shift Mode</div><div class="kv" style="color:#7ee3ff;" id="orgLiveShift">' + esc(mods.shiftCode) + '</div><div class="ks">' + mods.shiftThroughputMult.toFixed(2) + 'x throughput | ' + headcount.activeFloorVisible + ' 3D floor ops</div></div>';
    html += '  <div class="oemMiniKpi"><div class="kl">Monthly Org Payroll</div><div class="kv" style="color:#f7c774;" id="orgLivePayroll">' + fmtCompactUsd(summary.monthlyPayrollUsd) + '/mo</div><div class="ks">Exec ' + fmtCompactUsd(summary.executivePayrollUsd) + ' + Floor ' + fmtCompactUsd(summary.floorPayrollUsd) + '</div></div>';
    html += '  <div class="oemMiniKpi"><div class="kl">Active Plant Multipliers</div><div class="kv" style="font-size:13px;color:#6ef5b8;">OEE +' + mods.oeeBoostPct + '% | COGS -' + mods.cogsReductionPct + '%</div><div class="ks">CNC +' + mods.cncSpeedBoostPct + '% | Rob +' + mods.roboticsSpeedBoostPct + '% | Def -' + mods.defectReductionPct + '%</div></div>';
    html += '</div>';

    // Interactive Visual SVG Org Chart
    html += '<div class="orgChartWrap">';
    html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">';
    html += '    <div class="oemSecLabel" style="margin:0;">Interactive Tier-1 Factory Organization Chart (Click Any Seat to Inspect Candidates)</div>';
    html += '    <span class="oemPill cyan">Headcount: ' + headcount.totalHeadcount + ' (' + headcount.executives + ' Exec + ' + headcount.totalShiftCrew + ' Shift Crew)</span>';
    html += '  </div>';
    html += buildOrgChartSvg(ORG, orgState, mods, headcount, summary);
    html += '</div>';

    // Quick Role Selector Strip
    html += '<div class="orgRoleStrip">';
    for (let r = 0; r < ORG.ORG_ROLES.length; r++) {
      const role = ORG.ORG_ROLES[r];
      const hasSeated = !!ORG.getSeatedCandidate(orgState, role.id);
      const isSel = role.id === selectedRole.id;
      html += '<button type="button" class="orgRolePill' + (hasSeated ? " filled" : "") + (isSel ? " selected" : "") + '" data-select-role="' + esc(role.id) + '">' +
        '<span>' + esc(role.shortTitle) + '</span>' +
        '<span style="font-family:var(--font-mono);font-size:10px;opacity:0.85;">' + (hasSeated ? "FILLED" : "OPEN") + '</span>' +
        '</button>';
    }
    html += '</div>';

    // Focused Role Header + 3 Candidate Slate Cards
    html += '<div class="oemCard amber" style="margin-bottom:12px;">';
    html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px;">';
    html += '    <div>';
    html += '      <div class="oemSecLabel" style="margin-bottom:3px;">Candidate Slate | ' + esc(selectedRole.dept) + '</div>';
    html += '      <div style="font:700 16px/1.2 var(--font-ui);color:#eef2f6;">' + esc(selectedRole.title) + '</div>';
    html += '      <div style="font-size:12px;color:#b2c0cf;margin-top:2px;">' + esc(selectedRole.summary) + '</div>';
    html += '    </div>';
    if (seatedCand) {
      html += '    <span class="oemPill emerald">Seated: ' + esc(seatedCand.name) + ' (' + fmtCompactUsd(seatedCand.salaryMonthlyUsd) + '/mo)</span>';
    } else {
      html += '    <span class="oemPill amber">Seat Vacant | ' + esc(selectedRole.impactHint) + '</span>';
    }
    html += '  </div>';

    html += '  <div class="oemGrid3">';
    for (let c = 0; c < selectedRole.candidates.length; c++) {
      const cand = selectedRole.candidates[c];
      const isSeated = seatedCand && seatedCand.id === cand.id;
      const isReplace = !!seatedCand && !isSeated;
      const canAfford = !simState || simState.cash >= cand.signingFeeUsd;
      const cardCls = "orgCandCard" + (isSeated ? " seated" : (cand.tier === "Tier-1 Veteran" ? " veteran" : ""));

      html += '    <div class="' + cardCls + '">';
      html += '      <div>';
      html += '        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">';
      html += '          <div style="font:700 14px/1.2 var(--font-ui);color:#eef2f6;">' + esc(cand.name) + '</div>';
      html += '          <span class="oemChip ' + (isSeated ? "pass" : "") + '">' + esc(isSeated ? "SEATED" : cand.tier) + '</span>';
      html += '        </div>';
      html += '        <div style="font:600 11px/1.3 var(--font-mono);color:#90a3b7;margin-top:3px;">' + esc(cand.priorCompany) + ' | ' + cand.yearsExp + ' yrs</div>';
      html += '        <div style="font-size:12px;color:#c7d4e2;line-height:1.35;margin-top:6px;">' + esc(cand.bio) + '</div>';
      html += '        <div class="oemChipRow" style="margin-top:8px;">';
      for (let b = 0; b < cand.statBadges.length; b++) {
        html += '          <span class="oemChip pass">' + esc(cand.statBadges[b]) + '</span>';
      }
      html += '        </div>';
      html += '      </div>';

      html += '      <div style="padding-top:8px;border-top:1px solid rgba(186,204,224,0.12);">';
      html += '        <div style="display:flex;justify-content:space-between;font:600 11px/1.2 var(--font-mono);color:#cbd7e4;margin-bottom:8px;">';
      html += '          <span>Salary: ' + fmtUsd(cand.salaryMonthlyUsd) + '/mo</span>';
      html += '          <span style="color:#f7c774;">Signing: ' + fmtUsd(cand.signingFeeUsd) + '</span>';
      html += '        </div>';
      const btnLabel = isSeated
        ? "Seated in Role"
        : (isReplace ? ("Replace ($" + cand.signingFeeUsd.toLocaleString() + ")") : ("Hire Candidate ($" + cand.signingFeeUsd.toLocaleString() + ")"));
      html += '        <button type="button" class="oemBtn ' + (isSeated ? "emerald" : (canAfford ? "primary" : "")) + '" style="width:100%;" data-hire-role="' + esc(selectedRole.id) + '" data-hire-cand="' + esc(cand.id) + '"' + (isSeated || !canAfford ? " disabled" : "") + '>' + esc(btnLabel) + '</button>';
      html += '      </div>';
      html += '    </div>';
    }
    html += '  </div>';
    html += '</div>';

    // 1-Shift / 2-Shift Swing / 3-Shift 24/7 Expansion Cards with Live P&L ROI Preview
    html += '<div class="oemCard">';
    html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px;">';
    html += '    <div>';
    html += '      <div class="oemSecLabel" style="margin-bottom:3px;">Multi-Shift Operations Expansion (Live Throughput, 3D Floor Crew &amp; P&amp;L ROI)</div>';
    html += '      <div style="font-size:12px;color:#b2c0cf;">Adding Swing and Night shifts multiplies plant output (1.00x -> 1.85x -> 2.65x), adds shift differential payroll, and deploys extra Blender operators on the 3D floor.</div>';
    html += '    </div>';
    html += '    <span class="oemPill emerald">Current Run Rate: ' + fmtUsd(summary.monthlyRunRateUsd) + '/mo</span>';
    html += '  </div>';

    html += '  <div class="oemGrid3">';
    for (let s = 0; s < ORG.SHIFT_TIERS.length; s++) {
      const st = ORG.SHIFT_TIERS[s];
      const isActive = mods.activeShifts === st.shifts;
      const isUnlocked = mods.unlockedShifts >= st.shifts;
      const canUnlockNext = !isUnlocked && st.shifts === mods.unlockedShifts + 1;
      const needCost = isUnlocked ? 0 : st.activationCostUsd;
      const canAfford = !simState || simState.cash >= needCost;
      const canClick = !isActive && (isUnlocked || (canUnlockNext && canAfford));
      const roi = ORG.computeShiftRoiPreview(orgState, st.shifts, summary);

      html += '    <div class="orgShiftCard ' + (isActive ? "active" : (canClick ? "ready" : "")) + '">';
      html += '      <div>';
      html += '        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">';
      html += '          <div style="font:700 14px/1.2 var(--font-ui);color:#eef2f6;">' + esc(st.name) + '</div>';
      html += '          <span class="oemPill ' + (isActive ? "emerald" : "cyan") + '">' + st.throughputMult.toFixed(2) + 'x</span>';
      html += '        </div>';
      html += '        <div style="font:600 11px/1.3 var(--font-mono);color:#90a3b7;margin-top:3px;">' + esc(st.hoursLabel) + '</div>';
      html += '        <div style="font-size:12px;color:#c7d4e2;line-height:1.35;margin-top:6px;">' + esc(st.summary) + '</div>';

      html += '        <div style="display:flex;flex-direction:column;gap:4px;margin-top:8px;">';
      html += '          <div class="oemAuditRow"><span>Shift Differential</span><span style="font-family:var(--font-mono);color:#f7c774;">' + (st.shiftDiffPct > 0 ? ("+" + st.shiftDiffPct + "% Crew Diff") : "Base Day Rate") + '</span></div>';
      html += '          <div class="oemAuditRow"><span>Run-Rate Impact</span><span style="font-family:var(--font-mono);color:' + (roi.runRateDeltaUsd >= 0 ? "#6ef5b8" : "#f7c774") + ';">' + (isActive ? "Active Baseline" : ((roi.runRateDeltaUsd >= 0 ? "+" : "") + fmtCompactUsd(roi.runRateDeltaUsd) + "/mo")) + '</span></div>';
      html += '          <div class="oemAuditRow"><span>Payroll Delta</span><span style="font-family:var(--font-mono);color:#d7e3f0;">' + (isActive ? (fmtCompactUsd(summary.floorPayrollUsd) + "/mo") : ((roi.payrollDeltaUsd >= 0 ? "+" : "") + fmtCompactUsd(roi.payrollDeltaUsd) + "/mo")) + '</span></div>';
      html += '          <div class="oemAuditRow"><span>Net EBITDA ROI</span><span style="font-family:var(--font-mono);font-weight:700;color:' + (roi.netEbitdaDeltaUsd >= 0 ? "#6ef5b8" : "#ff9c94") + ';">' + (isActive ? "Active Mode" : ((roi.netEbitdaDeltaUsd >= 0 ? "+" : "") + fmtCompactUsd(roi.netEbitdaDeltaUsd) + "/mo")) + '</span></div>';
      html += '        </div>';
      html += '      </div>';

      let shiftBtnTxt = "Active Shift Mode";
      if (!isActive) {
        if (isUnlocked) {
          shiftBtnTxt = "Switch to " + st.shortLabel + " ($0)";
        } else if (canUnlockNext) {
          shiftBtnTxt = "Activate " + st.shortLabel + " ($" + st.activationCostUsd.toLocaleString() + ")";
        } else {
          shiftBtnTxt = "Unlock 2-Shift Swing First";
        }
      }
      html += '      <button type="button" class="oemBtn ' + (isActive ? "emerald" : (canClick ? "primary" : "")) + '" style="width:100%;" data-activate-shift="' + st.shifts + '"' + (canClick ? "" : " disabled") + '>' + esc(shiftBtnTxt) + '</button>';
      html += '    </div>';
    }
    html += '  </div>';
    html += '</div>';

    return html;
  }

  function renderPnlCreditTab(OEM, oemState, factoryState, simState, summary) {
    const creditUtilPct = summary.creditLimitUsd > 0
      ? Math.min(100, Math.round((summary.creditDrawnUsd / summary.creditLimitUsd) * 100))
      : 0;
    const latest = oemState.pnlHistory && oemState.pnlHistory.length > 0
      ? oemState.pnlHistory[oemState.pnlHistory.length - 1]
      : { revenue: 0, cogs: 0, ebitda: 0 };

    let html = "";
    // Unit-Economics KPI Strip
    html += '<div class="oemGrid4">';
    html += '  <div class="oemMiniKpi">';
    html += '    <div class="kl">Gross Margin %</div>';
    html += '    <div class="kv" style="color:#6ef5b8;" id="oemLiveGm">' + summary.unitGrossMarginPct.toFixed(1) + '%</div>';
    html += '    <div class="ks">ASP $' + summary.unitAsp + ' | COGS $' + summary.unitCogs.toFixed(0) + '</div>';
    html += '  </div>';
    html += '  <div class="oemMiniKpi">';
    html += '    <div class="kl">Monthly Run Rate</div>';
    html += '    <div class="kv" style="color:#7ee3ff;" id="oemLiveRunRate">' + fmtUsd(summary.monthlyRunRateUsd) + '</div>';
    html += '    <div class="ks">' + esc(summary.shiftCode || "1-SHIFT") + ' (' + Number(summary.shiftThroughputMult || 1).toFixed(2) + 'x) | ' + summary.metrics.unitsPerHour.toLocaleString() + ' u/hr</div>';
    html += '  </div>';
    html += '  <div class="oemMiniKpi">';
    html += '    <div class="kl">Cash Runway</div>';
    html += '    <div class="kv" style="color:' + (summary.cashFlowPositive ? "#6ef5b8" : "#f7c774") + ';">' + (summary.cashFlowPositive ? "Cash +" : (summary.runwayMonths + " mo")) + '</div>';
    html += '    <div class="ks" id="oemLiveCashKpi">Cash: ' + fmtUsd(summary.cashOnHandUsd) + '</div>';
    html += '  </div>';
    html += '  <div class="oemMiniKpi">';
    html += '    <div class="kl">Active Debt</div>';
    html += '    <div class="kv" style="color:' + (summary.totalDebtUsd > 0 ? "#f7c774" : "#eef2f6") + ';">' + fmtUsd(summary.totalDebtUsd) + '</div>';
    html += '    <div class="ks">Revolver APR: ' + summary.creditAprPct.toFixed(2) + '%</div>';
    html += '  </div>';
    html += '</div>';

    // Live SVG Revenue / COGS / EBITDA Trend Chart
    html += '<div class="oemChartWrap">';
    html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px;">';
    html += '    <div class="oemSecLabel" style="margin:0;">Live Operating P&amp;L Trend (Revenue, COGS, EBITDA)</div>';
    html += '    <div class="oemLegend">';
    html += '      <span style="color:#6ef5b8;"><span class="oemLegendDot" style="background:#38c98a;"></span>Revenue (' + fmtCompactUsd(latest.revenue) + ')</span>';
    html += '      <span style="color:#f7c774;"><span class="oemLegendDot" style="background:#e6a23c;"></span>COGS (' + fmtCompactUsd(latest.cogs) + ')</span>';
    html += '      <span style="color:#7ee3ff;"><span class="oemLegendDot" style="background:#57bce8;"></span>EBITDA (' + fmtCompactUsd(latest.ebitda) + ')</span>';
    html += '    </div>';
    html += '  </div>';
    html += '  <div id="oemSvgContainer">' + buildPnlSvgChart(oemState.pnlHistory) + '</div>';
    html += '</div>';

    // Bottom 2-column grid: P&L Breakdown Table + Revolving Credit Line
    html += '<div class="oemGrid2">';

    // Income Statement Table
    html += '<div class="oemCard">';
    html += '  <div class="oemSecLabel">Rolling 6-Period Income Statement</div>';
    html += '  <table class="oemTable">';
    html += '    <thead><tr><th>Line Item</th><th style="text-align:right;">Rolling Window</th><th style="text-align:right;">Unit / Rate</th></tr></thead>';
    html += '    <tbody>';
    html += '      <tr><td>OEM &amp; Floor Revenue</td><td class="num" style="color:#6ef5b8;">' + fmtUsd(summary.windowRevenueUsd) + '</td><td class="num">$' + summary.unitAsp.toFixed(2) + '/u</td></tr>';
    html += '      <tr><td>Raw Material COGS (' + esc(summary.supplier.name) + ')</td><td class="num" style="color:#f7c774;">-' + fmtUsd(summary.windowCogsUsd) + '</td><td class="num">-$' + summary.unitCogs.toFixed(2) + '/u</td></tr>';
    html += '      <tr><td><strong>Gross Profit</strong></td><td class="num" style="color:#6ef5b8;"><strong>' + fmtUsd(summary.windowGrossProfitUsd) + '</strong></td><td class="num"><strong>' + summary.grossMarginPct.toFixed(1) + '%</strong></td></tr>';
    const payDetail = (summary.shiftCode || "1-SHIFT") + " Floor " + fmtCompactUsd(summary.floorPayrollUsd || summary.monthlyPayrollUsd) +
      (summary.executivePayrollUsd > 0 ? (" + " + summary.orgExecCount + " Execs " + fmtCompactUsd(summary.executivePayrollUsd)) : "");
    html += '      <tr><td>Plant Payroll &amp; Burden <span style="font:500 10px/1 var(--font-mono);color:#8ea0b4;">(' + esc(payDetail) + ')</span></td><td class="num">-' + fmtUsd(summary.windowPayrollUsd) + '</td><td class="num" id="oemLivePayrollRate">' + fmtCompactUsd(summary.monthlyPayrollUsd) + '/mo</td></tr>';
    html += '      <tr><td>Credit &amp; Equipment Debt Service</td><td class="num">-' + fmtUsd(summary.windowDebtServiceUsd) + '</td><td class="num">' + fmtCompactUsd(summary.monthlyDebtServiceUsd) + '/mo</td></tr>';
    html += '      <tr><td><strong>Operating EBITDA</strong></td><td class="num" style="color:#7ee3ff;"><strong>' + fmtUsd(summary.windowEbitdaUsd) + '</strong></td><td class="num"><strong>' + fmtCompactUsd(summary.monthlyNetCashflow) + '/mo</strong></td></tr>';
    html += '    </tbody>';
    html += '  </table>';
    html += '</div>';

    // Revolving Credit Line & Equipment Financing
    const canDraw10 = summary.creditAvailableUsd >= 10000;
    const canDraw25 = summary.creditAvailableUsd >= 25000;
    const canRepay10 = summary.creditDrawnUsd > 0 && summary.cashOnHandUsd >= Math.min(10000, summary.creditDrawnUsd);
    const canRepayAll = summary.creditDrawnUsd > 0 && summary.cashOnHandUsd >= summary.creditDrawnUsd;
    const eqLoans = (simState && Array.isArray(simState.loans)) ? simState.loans : [];

    html += '<div class="oemCard amber">';
    html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">';
    html += '    <div class="oemSecLabel" style="margin:0;">Revolving Credit Line &amp; Equipment Financing</div>';
    html += '    <span class="oemPill amber">' + summary.creditAprPct.toFixed(2) + '% APR</span>';
    html += '  </div>';
    html += '  <div style="display:flex;justify-content:space-between;margin-top:8px;font:600 12px/1 var(--font-mono);color:#d7e3f0;">';
    html += '    <span>Drawn: ' + fmtUsd(summary.creditDrawnUsd) + '</span>';
    html += '    <span>Available: ' + fmtUsd(summary.creditAvailableUsd) + ' / ' + fmtUsd(summary.creditLimitUsd) + '</span>';
    html += '  </div>';
    html += '  <div class="oemBarTrack"><div class="oemBarFill amber" style="width:' + creditUtilPct + '%;"></div></div>';
    html += '  <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:11px;">';
    html += '    <button type="button" class="oemBtn primary" data-credit-draw="10000"' + (canDraw10 ? "" : " disabled") + '>Draw +$10,000</button>';
    html += '    <button type="button" class="oemBtn primary" data-credit-draw="25000"' + (canDraw25 ? "" : " disabled") + '>Draw +$25,000</button>';
    html += '    <button type="button" class="oemBtn emerald" data-credit-repay="10000"' + (canRepay10 ? "" : " disabled") + '>Repay $10,000</button>';
    html += '    <button type="button" class="oemBtn" data-credit-repay="all"' + (canRepayAll ? "" : " disabled") + '>Repay All</button>';
    html += '  </div>';
    html += '  <div style="margin-top:12px;padding-top:9px;border-top:1px solid rgba(186,204,224,0.14);">';
    html += '    <div style="font:700 10px/1 var(--font-mono);color:#9aa9ba;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:6px;">Equipment Term Loans (' + eqLoans.length + ' Active)</div>';
    if (eqLoans.length === 0) {
      html += '    <div style="font-size:12px;color:#9aa9ba;">No equipment term notes outstanding. Certifying ISO-9001 and IATF-16949 expands credit capacity and lowers APR.</div>';
    } else {
      for (let l = 0; l < eqLoans.length; l++) {
        const ln = eqLoans[l];
        html += '    <div class="oemAuditRow" style="margin-bottom:4px;"><span>' + esc(ln.name) + '</span><span style="font-family:var(--font-mono);color:#f7c774;">' + fmtUsd(ln.balance) + ' (' + ln.aprPct + '% APR)</span></div>';
      }
    }
    html += '  </div>';
    html += '</div>';

    html += '</div>'; // end Grid2
    return html;
  }

  function buildOrgChartSvg(ORG, orgState, mods, headcount, summary) {
    const W = 980;
    const H = 224;
    const roles = ORG.ORG_ROLES;
    const selectedId = orgState.selectedRoleId || roles[0].id;

    // Top CEO root node
    const ceoW = 340;
    const ceoH = 54;
    const ceoX = (W - ceoW) * 0.5;
    const ceoY = 10;

    // 6 executive role cards along the leadership row
    const colW = 152;
    const colGap = 10;
    const totalRowW = roles.length * colW + (roles.length - 1) * colGap;
    const startX = (W - totalRowW) * 0.5;
    const rowY = 92;
    const rowH = 82;
    const busY = 78;

    let lines = "";
    // Trunk from CEO to bus
    lines += '<line x1="' + (W * 0.5) + '" y1="' + (ceoY + ceoH) + '" x2="' + (W * 0.5) + '" y2="' + busY + '" stroke="rgba(230,162,60,0.65)" stroke-width="2"/>';
    const firstCx = startX + colW * 0.5;
    const lastCx = startX + (roles.length - 1) * (colW + colGap) + colW * 0.5;
    lines += '<line x1="' + firstCx + '" y1="' + busY + '" x2="' + lastCx + '" y2="' + busY + '" stroke="rgba(186,204,224,0.34)" stroke-width="2"/>';

    let nodes = "";
    for (let i = 0; i < roles.length; i++) {
      const role = roles[i];
      const x = startX + i * (colW + colGap);
      const cx = x + colW * 0.5;
      const seated = ORG.getSeatedCandidate(orgState, role.id);
      const isSelected = selectedId === role.id;
      const strokeCol = isSelected ? "#f7c774" : (seated ? "#38c98a" : "rgba(230,162,60,0.45)");
      const strokeW = isSelected ? "2.4" : "1.4";
      const dash = seated ? "" : ' stroke-dasharray="4 3"';
      const fillCol = isSelected
        ? (seated ? "#143528" : "#2b2113")
        : (seated ? "#102820" : "#111822");

      lines += '<line x1="' + cx + '" y1="' + busY + '" x2="' + cx + '" y2="' + rowY + '" stroke="' + (seated ? "rgba(56,201,138,0.65)" : "rgba(186,204,224,0.28)") + '" stroke-width="1.8"/>';
      lines += '<line x1="' + cx + '" y1="' + (rowY + rowH) + '" x2="' + cx + '" y2="188" stroke="rgba(87,188,232,0.28)" stroke-width="1.4" stroke-dasharray="3 3"/>';

      const badgeText = seated ? seated.statBadges[0] : "OPEN SEAT";
      const subText = seated ? seated.name : (role.svgHint || role.impactHint.split("|")[0].trim());
      const footText = seated ? (fmtCompactUsd(seated.salaryMonthlyUsd) + "/mo") : "Click to Hire";

      nodes += '<g class="orgSvgNode" data-select-role="' + esc(role.id) + '" role="button" tabindex="0" aria-label="' + esc(role.title) + '">';
      nodes += '  <rect class="orgNodeBox" x="' + x + '" y="' + rowY + '" width="' + colW + '" height="' + rowH + '" rx="9" fill="' + fillCol + '" stroke="' + strokeCol + '" stroke-width="' + strokeW + '"' + dash + '/>';
      nodes += '  <text x="' + (x + 10) + '" y="' + (rowY + 18) + '" fill="' + (isSelected ? "#f7c774" : role.accent) + '" font-size="10" font-weight="700" font-family="IBM Plex Mono, monospace">' + esc(role.code + " | " + role.shortTitle) + '</text>';
      nodes += '  <text x="' + (x + 10) + '" y="' + (rowY + 38) + '" fill="#eef2f6" font-size="12" font-weight="700" font-family="Space Grotesk, sans-serif">' + esc(subText.length > 18 ? subText.slice(0, 17) + "." : subText) + '</text>';
      nodes += '  <text x="' + (x + 10) + '" y="' + (rowY + 56) + '" fill="' + (seated ? "#6ef5b8" : "#e6a23c") + '" font-size="10" font-weight="700" font-family="IBM Plex Mono, monospace">' + esc(badgeText.length > 20 ? badgeText.slice(0, 19) + "." : badgeText) + '</text>';
      nodes += '  <text x="' + (x + 10) + '" y="' + (rowY + 72) + '" fill="#8ea0b4" font-size="10" font-family="IBM Plex Mono, monospace">' + esc(footText) + '</text>';
      nodes += '</g>';
    }

    // Bottom Shift 1/2/3 Operations Bar
    const shiftBarY = 188;
    const shiftBarH = 30;
    const segW = Math.floor((totalRowW - 12) / 3);
    let shiftSegs = "";
    const shiftLabels = [
      { n: 1, txt: "SHIFT 1 DAY | 06:00-14:30 | 1.00x" },
      { n: 2, txt: "SHIFT 2 SWING | 14:30-23:00 | 1.85x" },
      { n: 3, txt: "SHIFT 3 NIGHT 24/7 | 23:00-06:00 | 2.65x" }
    ];
    for (let s = 0; s < 3; s++) {
      const sx = startX + s * (segW + 6);
      const active = mods.activeShifts >= shiftLabels[s].n;
      const unlocked = mods.unlockedShifts >= shiftLabels[s].n;
      const fill = active ? "#123428" : (unlocked ? "#1a2431" : "#0f151e");
      const stroke = active ? "#38c98a" : (unlocked ? "rgba(230,162,60,0.45)" : "rgba(186,204,224,0.18)");
      const txtCol = active ? "#7ef5be" : (unlocked ? "#d2dde8" : "#6f8094");
      shiftSegs += '<rect x="' + sx + '" y="' + shiftBarY + '" width="' + segW + '" height="' + shiftBarH + '" rx="7" fill="' + fill + '" stroke="' + stroke + '" stroke-width="1.3"/>';
      shiftSegs += '<text x="' + (sx + segW * 0.5) + '" y="' + (shiftBarY + 19) + '" text-anchor="middle" fill="' + txtCol + '" font-size="10.5" font-weight="700" font-family="IBM Plex Mono, monospace">' + shiftLabels[s].txt + '</text>';
    }

    const ceoSub = mods.filledCount + "/6 Execs | " + headcount.totalHeadcount + " Total Staff | " + fmtCompactUsd(summary.monthlyPayrollUsd) + "/mo Payroll";

    return [
      '<svg class="orgSvg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Interactive Tier-1 Factory Organization Chart">',
      lines,
      '  <rect x="' + ceoX + '" y="' + ceoY + '" width="' + ceoW + '" height="' + ceoH + '" rx="10" fill="#1b2431" stroke="#e6a23c" stroke-width="1.8"/>',
      '  <text x="' + (W * 0.5) + '" y="' + (ceoY + 21) + '" text-anchor="middle" fill="#f7c774" font-size="11" font-weight="700" font-family="IBM Plex Mono, monospace">FOUNDER / CEO  |  ' + esc(mods.shiftCode) + '</text>',
      '  <text x="' + (W * 0.5) + '" y="' + (ceoY + 41) + '" text-anchor="middle" fill="#eef2f6" font-size="12" font-weight="600" font-family="IBM Plex Mono, monospace">' + esc(ceoSub) + '</text>',
      nodes,
      shiftSegs,
      '</svg>'
    ].join("");
  }

  function renderTeamOrgTab(OEM, ORG, oemState, factoryState, simState, summary) {
    const orgState = ORG.ensureOrgState(simState);
    const mods = ORG.getOrgModifiers(orgState);
    const headcount = ORG.computeOrgHeadcount(orgState, factoryState, simState);
    const selectedRole = ORG.getRoleById(orgState.selectedRoleId) || ORG.ORG_ROLES[0];
    const seatedCand = ORG.getSeatedCandidate(orgState, selectedRole.id);

    let html = "";

    // Top Org Telemetry Strip
    html += '<div class="oemGrid4">';
    html += '  <div class="oemMiniKpi"><div class="kl">Leadership Roster</div><div class="kv" style="color:' + (mods.vacantCount === 0 ? "#6ef5b8" : "#f7c774") + ';" id="orgLiveRoster">' + mods.filledCount + ' / ' + mods.totalRoles + ' Seated</div><div class="ks">' + (mods.vacantCount > 0 ? (mods.vacantCount + " key seats open") : "Full Tier-1 Executive Bench") + '</div></div>';
    html += '  <div class="oemMiniKpi"><div class="kl">Active Shift Mode</div><div class="kv" style="color:#7ee3ff;" id="orgLiveShift">' + esc(mods.shiftCode) + '</div><div class="ks">' + mods.shiftThroughputMult.toFixed(2) + 'x throughput | ' + headcount.activeFloorVisible + ' 3D floor ops</div></div>';
    html += '  <div class="oemMiniKpi"><div class="kl">Monthly Org Payroll</div><div class="kv" style="color:#f7c774;" id="orgLivePayroll">' + fmtCompactUsd(summary.monthlyPayrollUsd) + '/mo</div><div class="ks">Exec ' + fmtCompactUsd(summary.executivePayrollUsd) + ' + Floor ' + fmtCompactUsd(summary.floorPayrollUsd) + '</div></div>';
    html += '  <div class="oemMiniKpi"><div class="kl">Active Plant Multipliers</div><div class="kv" style="font-size:13px;color:#6ef5b8;">OEE +' + mods.oeeBoostPct + '% | COGS -' + mods.cogsReductionPct + '%</div><div class="ks">CNC +' + mods.cncSpeedBoostPct + '% | Rob +' + mods.roboticsSpeedBoostPct + '% | Def -' + mods.defectReductionPct + '%</div></div>';
    html += '</div>';

    // Interactive Visual SVG Org Chart
    html += '<div class="orgChartWrap">';
    html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">';
    html += '    <div class="oemSecLabel" style="margin:0;">Interactive Tier-1 Factory Organization Chart (Click Any Seat to Inspect Candidates)</div>';
    html += '    <span class="oemPill cyan">Headcount: ' + headcount.totalHeadcount + ' (' + headcount.executives + ' Exec + ' + headcount.totalShiftCrew + ' Shift Crew)</span>';
    html += '  </div>';
    html += buildOrgChartSvg(ORG, orgState, mods, headcount, summary);
    html += '</div>';

    // Quick Role Selector Strip
    html += '<div class="orgRoleStrip">';
    for (let r = 0; r < ORG.ORG_ROLES.length; r++) {
      const role = ORG.ORG_ROLES[r];
      const hasSeated = !!ORG.getSeatedCandidate(orgState, role.id);
      const isSel = role.id === selectedRole.id;
      html += '<button type="button" class="orgRolePill' + (hasSeated ? " filled" : "") + (isSel ? " selected" : "") + '" data-select-role="' + esc(role.id) + '">' +
        '<span>' + esc(role.shortTitle) + '</span>' +
        '<span style="font-family:var(--font-mono);font-size:10px;opacity:0.85;">' + (hasSeated ? "FILLED" : "OPEN") + '</span>' +
        '</button>';
    }
    html += '</div>';

    // Focused Role Header + 3 Candidate Slate Cards
    html += '<div class="oemCard amber" style="margin-bottom:12px;">';
    html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px;">';
    html += '    <div>';
    html += '      <div class="oemSecLabel" style="margin-bottom:3px;">Candidate Slate | ' + esc(selectedRole.dept) + '</div>';
    html += '      <div style="font:700 16px/1.2 var(--font-ui);color:#eef2f6;">' + esc(selectedRole.title) + '</div>';
    html += '      <div style="font-size:12px;color:#b2c0cf;margin-top:2px;">' + esc(selectedRole.summary) + '</div>';
    html += '    </div>';
    if (seatedCand) {
      html += '    <span class="oemPill emerald">Seated: ' + esc(seatedCand.name) + ' (' + fmtCompactUsd(seatedCand.salaryMonthlyUsd) + '/mo)</span>';
    } else {
      html += '    <span class="oemPill amber">Seat Vacant | ' + esc(selectedRole.impactHint) + '</span>';
    }
    html += '  </div>';

    html += '  <div class="oemGrid3">';
    for (let c = 0; c < selectedRole.candidates.length; c++) {
      const cand = selectedRole.candidates[c];
      const isSeated = seatedCand && seatedCand.id === cand.id;
      const isReplace = !!seatedCand && !isSeated;
      const canAfford = !simState || simState.cash >= cand.signingFeeUsd;
      const cardCls = "orgCandCard" + (isSeated ? " seated" : (cand.tier === "Tier-1 Veteran" ? " veteran" : ""));

      html += '    <div class="' + cardCls + '">';
      html += '      <div>';
      html += '        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">';
      html += '          <div style="font:700 14px/1.2 var(--font-ui);color:#eef2f6;">' + esc(cand.name) + '</div>';
      html += '          <span class="oemChip ' + (isSeated ? "pass" : "") + '">' + esc(isSeated ? "SEATED" : cand.tier) + '</span>';
      html += '        </div>';
      html += '        <div style="font:600 11px/1.3 var(--font-mono);color:#90a3b7;margin-top:3px;">' + esc(cand.priorCompany) + ' | ' + cand.yearsExp + ' yrs</div>';
      html += '        <div style="font-size:12px;color:#c7d4e2;line-height:1.35;margin-top:6px;">' + esc(cand.bio) + '</div>';
      html += '        <div class="oemChipRow" style="margin-top:8px;">';
      for (let b = 0; b < cand.statBadges.length; b++) {
        html += '          <span class="oemChip pass">' + esc(cand.statBadges[b]) + '</span>';
      }
      html += '        </div>';
      html += '      </div>';

      html += '      <div style="padding-top:8px;border-top:1px solid rgba(186,204,224,0.12);">';
      html += '        <div style="display:flex;justify-content:space-between;font:600 11px/1.2 var(--font-mono);color:#cbd7e4;margin-bottom:8px;">';
      html += '          <span>Salary: ' + fmtUsd(cand.salaryMonthlyUsd) + '/mo</span>';
      html += '          <span style="color:#f7c774;">Signing: ' + fmtUsd(cand.signingFeeUsd) + '</span>';
      html += '        </div>';
      const btnLabel = isSeated
        ? "Seated in Role"
        : (isReplace ? ("Replace ($" + cand.signingFeeUsd.toLocaleString() + ")") : ("Hire Candidate ($" + cand.signingFeeUsd.toLocaleString() + ")"));
      html += '        <button type="button" class="oemBtn ' + (isSeated ? "emerald" : (canAfford ? "primary" : "")) + '" style="width:100%;" data-hire-role="' + esc(selectedRole.id) + '" data-hire-cand="' + esc(cand.id) + '"' + (isSeated || !canAfford ? " disabled" : "") + '>' + esc(btnLabel) + '</button>';
      html += '      </div>';
      html += '    </div>';
    }
    html += '  </div>';
    html += '</div>';

    // 1-Shift / 2-Shift Swing / 3-Shift 24/7 Expansion Cards with Live P&L ROI Preview
    html += '<div class="oemCard">';
    html += '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px;">';
    html += '    <div>';
    html += '      <div class="oemSecLabel" style="margin-bottom:3px;">Multi-Shift Operations Expansion (Live Throughput, 3D Floor Crew &amp; P&amp;L ROI)</div>';
    html += '      <div style="font-size:12px;color:#b2c0cf;">Adding Swing and Night shifts multiplies plant output (1.00x -> 1.85x -> 2.65x), adds shift differential payroll, and deploys extra Blender operators on the 3D floor.</div>';
    html += '    </div>';
    html += '    <span class="oemPill emerald">Current Run Rate: ' + fmtUsd(summary.monthlyRunRateUsd) + '/mo</span>';
    html += '  </div>';

    html += '  <div class="oemGrid3">';
    for (let s = 0; s < ORG.SHIFT_TIERS.length; s++) {
      const st = ORG.SHIFT_TIERS[s];
      const isActive = mods.activeShifts === st.shifts;
      const isUnlocked = mods.unlockedShifts >= st.shifts;
      const canUnlockNext = !isUnlocked && st.shifts === mods.unlockedShifts + 1;
      const needCost = isUnlocked ? 0 : st.activationCostUsd;
      const canAfford = !simState || simState.cash >= needCost;
      const canClick = !isActive && (isUnlocked || (canUnlockNext && canAfford));
      const roi = ORG.computeShiftRoiPreview(orgState, st.shifts, summary);

      html += '    <div class="orgShiftCard ' + (isActive ? "active" : (canClick ? "ready" : "")) + '">';
      html += '      <div>';
      html += '        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">';
      html += '          <div style="font:700 14px/1.2 var(--font-ui);color:#eef2f6;">' + esc(st.name) + '</div>';
      html += '          <span class="oemPill ' + (isActive ? "emerald" : "cyan") + '">' + st.throughputMult.toFixed(2) + 'x</span>';
      html += '        </div>';
      html += '        <div style="font:600 11px/1.3 var(--font-mono);color:#90a3b7;margin-top:3px;">' + esc(st.hoursLabel) + '</div>';
      html += '        <div style="font-size:12px;color:#c7d4e2;line-height:1.35;margin-top:6px;">' + esc(st.summary) + '</div>';

      html += '        <div style="display:flex;flex-direction:column;gap:4px;margin-top:8px;">';
      html += '          <div class="oemAuditRow"><span>Shift Differential</span><span style="font-family:var(--font-mono);color:#f7c774;">' + (st.shiftDiffPct > 0 ? ("+" + st.shiftDiffPct + "% Crew Diff") : "Base Day Rate") + '</span></div>';
      html += '          <div class="oemAuditRow"><span>Run-Rate Impact</span><span style="font-family:var(--font-mono);color:' + (roi.runRateDeltaUsd >= 0 ? "#6ef5b8" : "#f7c774") + ';">' + (isActive ? "Active Baseline" : ((roi.runRateDeltaUsd >= 0 ? "+" : "") + fmtCompactUsd(roi.runRateDeltaUsd) + "/mo")) + '</span></div>';
      html += '          <div class="oemAuditRow"><span>Payroll Delta</span><span style="font-family:var(--font-mono);color:#d7e3f0;">' + (isActive ? (fmtCompactUsd(summary.floorPayrollUsd) + "/mo") : ((roi.payrollDeltaUsd >= 0 ? "+" : "") + fmtCompactUsd(roi.payrollDeltaUsd) + "/mo")) + '</span></div>';
      html += '          <div class="oemAuditRow"><span>Net EBITDA ROI</span><span style="font-family:var(--font-mono);font-weight:700;color:' + (roi.netEbitdaDeltaUsd >= 0 ? "#6ef5b8" : "#ff9c94") + ';">' + (isActive ? "Active Mode" : ((roi.netEbitdaDeltaUsd >= 0 ? "+" : "") + fmtCompactUsd(roi.netEbitdaDeltaUsd) + "/mo")) + '</span></div>';
      html += '        </div>';
      html += '      </div>';

      let shiftBtnTxt = "Active Shift Mode";
      if (!isActive) {
        if (isUnlocked) {
          shiftBtnTxt = "Switch to " + st.shortLabel + " ($0)";
        } else if (canUnlockNext) {
          shiftBtnTxt = "Activate " + st.shortLabel + " ($" + st.activationCostUsd.toLocaleString() + ")";
        } else {
          shiftBtnTxt = "Unlock 2-Shift Swing First";
        }
      }
      html += '      <button type="button" class="oemBtn ' + (isActive ? "emerald" : (canClick ? "primary" : "")) + '" style="width:100%;" data-activate-shift="' + st.shifts + '"' + (canClick ? "" : " disabled") + '>' + esc(shiftBtnTxt) + '</button>';
      html += '    </div>';
    }
    html += '  </div>';
    html += '</div>';

    return html;
  }

  function updateHeaderBadges(oemState, simState, summary) {
    const cashEl = document.getElementById("oemHeadCash");
    if (cashEl) cashEl.textContent = "Cash: " + fmtUsd(simState ? simState.cash : 0);
    const shareEl = document.getElementById("oemHeadShare");
    if (shareEl) shareEl.textContent = "Mkt Share: " + summary.tier1MarketSharePct.toFixed(1) + "%";
    const shiftEl = document.getElementById("oemHeadShift");
    if (shiftEl) {
      shiftEl.textContent = summary.shiftCode || "1-SHIFT";
      shiftEl.className = "oemPill " + (summary.activeShifts >= 3 ? "emerald" : summary.activeShifts === 2 ? "cyan" : "amber");
    }
    const certEl = document.getElementById("oemHeadCert");
    if (certEl) certEl.textContent = "Cert: " + summary.cert.short;

    const supplyTab = document.getElementById("oemTabSupply");
    if (supplyTab) {
      supplyTab.innerHTML = oemState.activeShock
        ? 'Supply &amp; Quality <span class="oemAlertDot" aria-label="Supply alert"></span>'
        : "Supply &amp; Quality";
    }

    const orgTab = document.getElementById("oemTabOrg");
    if (orgTab) {
      const ORG = getOrgApi();
      const orgS = ORG && simState ? ORG.ensureOrgState(simState) : null;
      const mods = ORG && orgS ? ORG.getOrgModifiers(orgS) : null;
      if (mods) {
        const badgeCls = mods.vacantCount === 0 ? "orgTabCount full" : "orgTabCount";
        const badgeLbl = mods.vacantCount === 0 ? (mods.filledCount + "/" + mods.totalRoles) : (mods.vacantCount + " Open");
        orgTab.innerHTML = 'Team &amp; Org <span class="' + badgeCls + '">' + esc(badgeLbl) + '</span>';
      }
    }
  }

  function bindBodyActions(OEM, oemState, factoryState, simState) {
    const body = document.getElementById("oemModalBody");
    if (!body) return;

    const closeNotice = document.getElementById("oemDismissNotice");
    if (closeNotice) {
      closeNotice.addEventListener("click", function () {
        notice = null;
        render();
      });
    }

    body.querySelectorAll("[data-accept-po]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const id = btn.getAttribute("data-accept-po");
        const res = OEM.acceptContract(oemState, id, factoryState);
        if (res.ok) {
          playSfx("sfx_order_chime");
          showNotice("Awarded PO: " + res.activeContract.title + " (" + res.activeContract.qty + " units @ $" + res.activeContract.unitPrice + "/u).", "emerald");
          if (cfg && cfg.onMutated) cfg.onMutated();
        } else {
          playSfx("sfx_ratchet");
          showNotice(res.reason, "danger");
        }
        render();
      });
    });

    body.querySelectorAll("[data-select-supplier]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const id = btn.getAttribute("data-select-supplier");
        const res = OEM.selectSupplier(oemState, id, simState);
        if (res.ok) {
          playSfx("sfx_order_chime");
          showNotice("Signed supplier contract: " + res.supplier.name + " (-" + Math.round(res.supplier.cogsDiscount * 100) + "% COGS).", "emerald");
          if (cfg && cfg.onMutated) cfg.onMutated();
        } else {
          playSfx("sfx_ratchet");
          showNotice(res.reason, "danger");
        }
        render();
      });
    });

    body.querySelectorAll("[data-replenish-stock]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const res = OEM.replenishBilletStock(oemState, factoryState, simState);
        if (res.ok) {
          playSfx("sfx_metal_pick");
          showNotice("Added +" + res.added + " billet/wax kits to safety stock ($" + res.cost.toLocaleString() + ").", "emerald");
          if (cfg && cfg.onMutated) cfg.onMutated();
        } else {
          playSfx("sfx_ratchet");
          showNotice(res.reason, "danger");
        }
        render();
      });
    });

    body.querySelectorAll("[data-resolve-shock]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const optId = btn.getAttribute("data-resolve-shock");
        const res = OEM.resolveSupplyShock(oemState, optId, simState);
        if (res.ok) {
          playSfx("sfx_order_chime");
          showNotice(res.outcome, "emerald");
          if (cfg && cfg.onMutated) cfg.onMutated();
        } else {
          playSfx("sfx_ratchet");
          showNotice(res.reason, "danger");
        }
        render();
      });
    });

    body.querySelectorAll("[data-trigger-shock]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const res = OEM.triggerSupplyShock(oemState);
        if (res.ok) {
          playSfx("sfx_metal_pick");
          showNotice("Supply-chain disruption active: " + res.shock.title, "amber");
          if (cfg && cfg.onMutated) cfg.onMutated();
        }
        render();
      });
    });

    body.querySelectorAll("[data-run-audit]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const certId = btn.getAttribute("data-run-audit");
        const res = OEM.runCertificationAudit(oemState, certId, factoryState, simState);
        if (res.ok) {
          playSfx("sfx_order_chime");
          showNotice("Plant certified: " + res.cert.name + "! New OEM tiers and credit capacity unlocked.", "emerald");
          if (cfg && cfg.onMutated) cfg.onMutated();
        } else {
          playSfx("sfx_ratchet");
          showNotice(res.reason, "danger");
        }
        render();
      });
    });

    body.querySelectorAll("[data-credit-draw]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const amt = parseInt(btn.getAttribute("data-credit-draw"), 10);
        const res = OEM.drawCreditLine(oemState, simState, factoryState, amt);
        if (res.ok) {
          playSfx("sfx_order_chime");
          showNotice("Drew $" + res.drawn.toLocaleString() + " from Revolving Credit Line.", "emerald");
          if (cfg && cfg.onMutated) cfg.onMutated();
        } else {
          playSfx("sfx_ratchet");
          showNotice(res.reason, "danger");
        }
        render();
      });
    });

    body.querySelectorAll("[data-credit-repay]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const raw = btn.getAttribute("data-credit-repay");
        const amt = raw === "all" ? "all" : parseInt(raw, 10);
        const res = OEM.repayCreditLine(oemState, simState, amt);
        if (res.ok) {
          playSfx("sfx_metal_pick");
          showNotice("Repaid $" + res.repaid.toLocaleString() + " on Revolving Credit Line.", "emerald");
          if (cfg && cfg.onMutated) cfg.onMutated();
        } else {
          playSfx("sfx_ratchet");
          showNotice(res.reason, "danger");
        }
        render();
      });
    });

    const ORG = getOrgApi();
    if (ORG && simState) {
      const orgState = ORG.ensureOrgState(simState);

      body.querySelectorAll("[data-select-role]").forEach(function (el) {
        el.addEventListener("click", function () {
          const rid = el.getAttribute("data-select-role");
          if (rid && rid !== orgState.selectedRoleId) {
            orgState.selectedRoleId = rid;
            playSfx("sfx_ui_click");
            render();
          }
        });
      });

      body.querySelectorAll("[data-hire-role]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          const rid = btn.getAttribute("data-hire-role");
          const cid = btn.getAttribute("data-hire-cand");
          const res = ORG.hireCandidate(orgState, rid, cid, simState);
          if (res.ok) {
            playSfx("sfx_order_chime");
            const actionTxt = res.replaced
              ? ("Replaced " + res.replaced.name + " with " + res.candidate.name)
              : ("Hired " + res.candidate.name);
            showNotice(actionTxt + " as " + res.role.title + " (" + res.candidate.statBadges.join(", ") + ").", "emerald");
            if (cfg && cfg.onMutated) cfg.onMutated({ orgChanged: true });
          } else {
            playSfx("sfx_ratchet");
            showNotice(res.reason, "danger");
          }
          render();
        });
      });

      body.querySelectorAll("[data-activate-shift]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          const shifts = parseInt(btn.getAttribute("data-activate-shift"), 10);
          const res = ORG.activateShiftTier(orgState, shifts, simState);
          if (res.ok) {
            playSfx("sfx_order_chime");
            showNotice(
              (res.unlockedNow ? "Activated " : "Switched to ") +
                res.tier.name + " (" + res.tier.throughputMult.toFixed(2) + "x plant output, 3D floor crew expanded).",
              "emerald"
            );
            if (cfg && cfg.onMutated) cfg.onMutated({ orgChanged: true, shiftChanged: true });
          } else {
            playSfx("sfx_ratchet");
            showNotice(res.reason, "danger");
          }
          render();
        });
      });
    }
  }

  function render() {
    const OEM = getOemApi();
    if (!OEM || !cfg || !modalEl) return;
    const simState = cfg.getSimState ? cfg.getSimState() : null;
    const factoryState = cfg.getFactoryState ? cfg.getFactoryState() : null;
    const oemState = OEM.ensureOemState(simState);
    const summary = OEM.getPnlSummary(oemState, factoryState, simState);

    updateHeaderBadges(oemState, simState, summary);
    modalEl.querySelectorAll("[data-oem-tab]").forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-oem-tab") === activeTab);
    });

    const body = document.getElementById("oemModalBody");
    if (!body) return;

    let html = "";
    if (notice && notice.text) {
      html += '<div class="oemNotice ' + esc(notice.tone) + '"><span>' + esc(notice.text) + '</span><button type="button" class="oemBtn" id="oemDismissNotice" style="padding:4px 8px;">Dismiss</button></div>';
    }

    if (activeTab === "contracts") {
      html += renderContractsTab(OEM, oemState, factoryState, simState, summary);
    } else if (activeTab === "supply") {
      html += renderSupplyQualityTab(OEM, oemState, factoryState, simState, summary);
    } else if (activeTab === "org" && getOrgApi()) {
      html += renderTeamOrgTab(OEM, getOrgApi(), oemState, factoryState, simState, summary);
    } else {
      html += renderPnlCreditTab(OEM, oemState, factoryState, simState, summary);
    }

    body.innerHTML = html;
    bindBodyActions(OEM, oemState, factoryState, simState);
  }

  // Lightweight live telemetry patch while modal stays open (never clobbers button click targets!)
  function refreshLive() {
    if (!isOpenFlag || !modalEl || !cfg) return;
    const OEM = getOemApi();
    if (!OEM) return;
    const simState = cfg.getSimState ? cfg.getSimState() : null;
    const factoryState = cfg.getFactoryState ? cfg.getFactoryState() : null;
    const oemState = OEM.ensureOemState(simState);
    const summary = OEM.getPnlSummary(oemState, factoryState, simState);

    updateHeaderBadges(oemState, simState, summary);

    if (activeTab === "contracts") {
      const shareEl = document.getElementById("oemLiveShareVal");
      if (shareEl) shareEl.textContent = summary.tier1MarketSharePct.toFixed(1) + "%";
      const shareBar = document.getElementById("oemLiveShareBar");
      if (shareBar) shareBar.style.width = Math.min(100, Math.round((summary.tier1MarketSharePct / 30) * 100)) + "%";
      const oeeEl = document.getElementById("oemLiveOeeVal");
      if (oeeEl) oeeEl.textContent = summary.metrics.oeePct.toFixed(1) + "%";

      const ac = oemState.activeContract;
      const poText = document.getElementById("oemLivePoText");
      const poBar = document.getElementById("oemLivePoBar");
      if (ac && poText && poBar) {
        const pct = Math.min(100, Math.round((ac.shipped / Math.max(1, ac.qty)) * 100));
        poText.textContent = "Shipped from 3D Palletizers: " + ac.shipped.toLocaleString() + " / " + ac.qty.toLocaleString() + " units (" + pct + "%)";
        poBar.style.width = pct + "%";
      } else if (!ac && poText) {
        // Active PO just completed -> full re-render to celebrate & unlock next bid
        render();
      }
    } else if (activeTab === "supply") {
      const sup = summary.supplier;
      const effBuf = summary.effectiveBufferMax || sup.bufferMax;
      const stockPct = Math.min(100, Math.round((oemState.billetStock / Math.max(1, effBuf)) * 100));
      const bar = document.getElementById("oemLiveStockBar");
      if (bar) bar.style.width = stockPct + "%";
      const txt = document.getElementById("oemLiveStockText");
      if (txt) {
        const daysCover = Math.max(1, Math.round(oemState.billetStock / Math.max(18, Math.round((summary.metrics.unitsPerHour || 30) * 0.6))));
        txt.textContent = oemState.billetStock.toLocaleString() + " / " + effBuf.toLocaleString() + " kits (" + daysCover + "d cover)";
      }
    } else if (activeTab === "pnl") {
      const svgBox = document.getElementById("oemSvgContainer");
      if (svgBox) svgBox.innerHTML = buildPnlSvgChart(oemState.pnlHistory);
      const rrEl = document.getElementById("oemLiveRunRate");
      if (rrEl) rrEl.textContent = fmtUsd(summary.monthlyRunRateUsd);
      const gmEl = document.getElementById("oemLiveGm");
      if (gmEl) gmEl.textContent = summary.unitGrossMarginPct.toFixed(1) + "%";
      const cashKpi = document.getElementById("oemLiveCashKpi");
      if (cashKpi) cashKpi.textContent = "Cash: " + fmtUsd(summary.cashOnHandUsd);
      const payEl = document.getElementById("oemLivePayrollRate");
      if (payEl) payEl.textContent = fmtCompactUsd(summary.monthlyPayrollUsd) + "/mo";
    } else if (activeTab === "org") {
      const payEl = document.getElementById("orgLivePayroll");
      if (payEl) payEl.textContent = fmtCompactUsd(summary.monthlyPayrollUsd) + "/mo";
    }
  }

  function init(options) {
    cfg = options || {};
  }

  function open(tab, silent) {
    if (!cfg) return;
    if (tab === "contracts" || tab === "supply" || tab === "pnl" || tab === "org") {
      activeTab = tab;
    }
    ensureModal();
    isOpenFlag = true;
    modalEl.classList.remove("hidden");
    render();
    const body = document.getElementById("oemModalBody");
    if (body) body.scrollTop = 0;
    if (!silent) playSfx("sfx_ui_click");
    if (cfg.onOpenChange) cfg.onOpenChange(true);
  }

  function close(silent) {
    if (!isOpenFlag) return;
    isOpenFlag = false;
    if (modalEl) modalEl.classList.add("hidden");
    if (!silent) playSfx("sfx_ui_click");
    if (cfg && cfg.onOpenChange) cfg.onOpenChange(false);
  }

  function destroy() {
    isOpenFlag = false;
    if (modalEl && modalEl.parentNode) modalEl.parentNode.removeChild(modalEl);
    modalEl = null;
    if (styleEl && styleEl.parentNode) styleEl.parentNode.removeChild(styleEl);
    styleEl = null;
    notice = null;
  }

  root.EPIPHANY_OEM_UI = {
    init: init,
    open: open,
    close: close,
    destroy: destroy,
    render: render,
    refreshLive: refreshLive,
    isOpen: function () { return isOpenFlag; },
    getActiveTab: function () { return activeTab; },
    setTab: function (tab) {
      if (tab === "contracts" || tab === "supply" || tab === "pnl" || tab === "org") {
        activeTab = tab;
        if (isOpenFlag) render();
      }
    }
  };
})(typeof globalThis !== "undefined" ? globalThis : this);
