/* Epiphany Act 2: Interactive Executive UI Overlay & 3D Garage Folding-Table Props */
(function (root) {
  "use strict";

  const ACT2 = root.EPIPHANY_ACT2;
  const SIM = root.EPIPHANY_SIM;

  let bridge = null;
  let activeTab = "lot"; // lot | floor | deck | pitch
  let wageDrafts = {}; // { workerId: hourlyOffer }
  let tsDraft = null; // { checkSize, equityPct, aprPct, rebatePerUnit }
  let noticeMsg = null; // { text, tone }

  // 3D Garage Folding-Table & Crew Props State
  let crew3DGroup = null;
  let animatedWorkers = []; // [{ leftArm, rightArm, leftForearm, rightForearm, head, isGlb, phase }]
  let last3DSignature = "";

  const WORKER_ARCHETYPE_MAP = {
    carlos_m: { node: "worker_machinist", scale: 1.00 },
    marek_p:  { node: "worker_machinist", scale: 1.02 },
    devon_r:  { node: "worker_mechanic",  scale: 1.00 },
    jules_d:  { node: "worker_mechanic",  scale: 0.98 },
    hector_v: { node: "worker_carpenter", scale: 1.00 },
    elena_s:  { node: "worker_carpenter", scale: 0.95 },
    big_ray:  { node: "worker_packer",    scale: 1.04 },
    toby_k:   { node: "worker_packer",    scale: 0.94 }
  };

  function findPivotByPrefix(rootObj, prefix) {
    let found = null;
    rootObj.traverse(function (o) {
      if (found || !o.name) return;
      if (o.name === prefix || o.name.indexOf(prefix + ".") === 0 || (o.name.indexOf(prefix) === 0 && /^\d+$/.test(o.name.slice(prefix.length)))) {
        found = o;
      }
    });
    return found;
  }

  function getWorkerArchetypeInfo(worker) {
    if (worker && worker.id && WORKER_ARCHETYPE_MAP[worker.id]) {
      return WORKER_ARCHETYPE_MAP[worker.id];
    }
    const st = worker && worker.stationId;
    if (st === "prep_deburr") return { node: "worker_carpenter", scale: 1.0 };
    if (st === "leak_dyno_qc") return { node: "worker_mechanic", scale: 1.0 };
    if (st === "pack_ship") return { node: "worker_packer", scale: 1.0 };
    return { node: "worker_machinist", scale: 1.0 };
  }

  const STATION_COORDS = {
    prep_deburr: { x: 1.85, z: -0.95, rotY: -Math.PI * 0.5 },
    manual_assembly: { x: 1.85, z: 0.72, rotY: -Math.PI * 0.5 },
    leak_dyno_qc: { x: 0.42, z: 0.58, rotY: Math.PI * 0.5 },
    pack_ship: { x: 0.48, z: 2.05, rotY: Math.PI }
  };

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtMoney(n) {
    const num = Number(n || 0);
    if (Math.abs(num) >= 1000000) return "$" + (num / 1000000).toFixed(2) + "M";
    return "$" + Math.round(num).toLocaleString();
  }

  function fmtK(n) {
    const num = Number(n || 0);
    if (Math.abs(num) >= 1000000) return "$" + (num / 1000000).toFixed(2) + "M";
    if (Math.abs(num) >= 10000) return "$" + Math.round(num / 1000) + "K";
    return "$" + Math.round(num).toLocaleString();
  }

  function injectStyles() {
    if (document.getElementById("act2Styles")) return;
    const style = document.createElement("style");
    style.id = "act2Styles";
    style.textContent = [
      "#act2Modal {",
      "  position: fixed; inset: 0; z-index: 34;",
      "  display: flex; align-items: center; justify-content: center;",
      "  padding: 14px; background: rgba(5, 8, 12, 0.78); backdrop-filter: blur(10px);",
      "}",
      "#act2Modal.hidden { display: none !important; }",
      ".a2Shell {",
      "  width: min(1140px, 100%); height: min(760px, calc(100vh - 28px));",
      "  display: flex; flex-direction: column; border-radius: 16px;",
      "  background: #0d131a; border: 1px solid rgba(230, 162, 60, 0.44);",
      "  box-shadow: 0 28px 72px rgba(0, 0, 0, 0.78); overflow: hidden;",
      "}",
      ".a2Top {",
      "  display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;",
      "  padding: 12px 18px; background: #121a23; border-bottom: 1px solid rgba(186, 204, 224, 0.16);",
      "}",
      ".a2Eyebrow {",
      "  font: 700 10px/1 var(--font-mono); color: #e6a23c; letter-spacing: 0.13em; text-transform: uppercase;",
      "}",
      ".a2Title { margin: 3px 0 0; font-size: 17px; font-weight: 700; color: #eef2f6; }",
      ".a2Badges { display: flex; gap: 7px; align-items: center; flex-wrap: wrap; }",
      ".a2Tabs {",
      "  display: flex; gap: 6px; padding: 9px 18px; background: #0f161f;",
      "  border-bottom: 1px solid rgba(186, 204, 224, 0.14); overflow-x: auto;",
      "}",
      ".a2Tab {",
      "  padding: 7px 13px; border-radius: 8px; border: 1px solid rgba(186, 204, 224, 0.16);",
      "  background: rgba(18, 25, 34, 0.9); color: #b2becb; font: 600 12px/1.1 var(--font-ui);",
      "  white-space: nowrap; transition: border-color 0.14s ease, color 0.14s ease, background 0.14s ease;",
      "}",
      ".a2Tab:hover { border-color: rgba(230, 162, 60, 0.48); color: #eef2f6; }",
      ".a2Tab.active {",
      "  border-color: #e6a23c; background: rgba(54, 40, 18, 0.88); color: #f7c774;",
      "}",
      ".a2Body {",
      "  flex: 1; overflow-y: auto; overflow-x: hidden; padding: 14px 18px 18px;",
      "  scrollbar-width: thin; scrollbar-color: rgba(230, 162, 60, 0.55) rgba(10, 14, 19, 0.9);",
      "}",
      ".a2Body::-webkit-scrollbar { width: 8px; height: 8px; }",
      ".a2Body::-webkit-scrollbar-track { background: rgba(10, 14, 19, 0.92); border-radius: 99px; }",
      ".a2Body::-webkit-scrollbar-thumb { background: linear-gradient(180deg, rgba(230,162,60,0.7), rgba(168,112,34,0.7)); border-radius: 99px; }",
      ".a2Notice {",
      "  margin-bottom: 12px; padding: 9px 13px; border-radius: 10px; font-size: 12px;",
      "  background: rgba(24, 34, 46, 0.92); border: 1px solid rgba(230, 162, 60, 0.42); color: #f3e8d2;",
      "  display: flex; justify-content: space-between; align-items: center; gap: 10px;",
      "}",
      ".a2Notice.good { border-color: rgba(56, 201, 138, 0.5); background: rgba(15, 36, 28, 0.92); color: #d8f5e7; }",
      ".a2Notice.danger { border-color: rgba(224, 90, 79, 0.55); background: rgba(44, 19, 18, 0.92); color: #fad6d2; }",
      ".a2HeaderBar {",
      "  display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;",
      "  padding: 11px 14px; border-radius: 12px; background: #131b25; border: 1px solid rgba(186, 204, 224, 0.16);",
      "  margin-bottom: 12px;",
      "}",
      ".a2Grid2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }",
      ".a2Grid3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }",
      ".a2Grid4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 9px; }",
      ".a2Grid5 { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 8px; }",
      ".a2InvCompact { padding: 9px 10px; gap: 5px; }",
      ".a2Card {",
      "  padding: 13px 14px; border-radius: 12px; background: #131b24;",
      "  border: 1px solid rgba(186, 204, 224, 0.16); display: flex; flex-direction: column; gap: 8px; min-width: 0;",
      "}",
      ".a2Card.amber { border-color: rgba(230, 162, 60, 0.46); }",
      ".a2Card.green { border-color: rgba(56, 201, 138, 0.48); }",
      ".a2Card.dim { opacity: 0.65; }",
      ".a2Kpi {",
      "  padding: 10px 11px; border-radius: 10px; background: #121a23; border: 1px solid rgba(186, 204, 224, 0.15); min-width: 0;",
      "}",
      ".a2Kpi span { display: block; font: 600 10px/1.1 var(--font-mono); text-transform: uppercase; letter-spacing: 0.08em; color: #798798; margin-bottom: 4px; }",
      ".a2Kpi b { display: block; font: 700 17px/1.1 var(--font-mono); color: #eef2f6; font-variant-numeric: tabular-nums; }",
      ".a2Kpi.amber b { color: #f7c774; }",
      ".a2Kpi.green b { color: #38c98a; }",
      ".a2Kpi.cyan b { color: #57bce8; }",
      ".a2Kpi.danger b { color: #e05a4f; }",
      ".a2Kpi small { display: block; margin-top: 3px; font-size: 11px; color: #96a4b5; }",
      ".a2Row { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }",
      ".a2Pill {",
      "  display: inline-flex; align-items: center; padding: 3px 8px; border-radius: 999px;",
      "  font: 600 10px/1.1 var(--font-mono); border: 1px solid rgba(186, 204, 224, 0.2); color: #b2becb; background: rgba(10, 15, 21, 0.65);",
      "}",
      ".a2Pill.amber { border-color: rgba(230, 162, 60, 0.5); color: #f7c774; }",
      ".a2Pill.green { border-color: rgba(56, 201, 138, 0.5); color: #38c98a; }",
      ".a2Pill.cyan { border-color: rgba(87, 188, 232, 0.5); color: #57bce8; }",
      ".a2Pill.danger { border-color: rgba(224, 90, 79, 0.55); color: #f28b82; }",
      ".a2StatBars { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 7px; }",
      ".a2StatItem { font-size: 11px; }",
      ".a2StatTop { display: flex; justify-content: space-between; font-family: var(--font-mono); font-size: 10px; color: #9fb0c2; margin-bottom: 3px; }",
      ".a2Track { height: 6px; border-radius: 99px; background: #0a0f15; border: 1px solid rgba(186, 204, 224, 0.14); overflow: hidden; }",
      ".a2Fill { height: 100%; border-radius: 99px; background: linear-gradient(90deg, #e6a23c, #f7c774); }",
      ".a2Fill.green { background: linear-gradient(90deg, #27a36e, #38c98a); }",
      ".a2Fill.cyan { background: linear-gradient(90deg, #328eb8, #57bce8); }",
      ".a2Fill.danger { background: linear-gradient(90deg, #b83d33, #e05a4f); }",
      ".a2Quote {",
      "  padding: 7px 10px; border-radius: 8px; background: #0e141c; border: 1px solid rgba(186, 204, 224, 0.13);",
      "  font-size: 11px; color: #c7d2df; line-height: 1.4;",
      "}",
      ".a2NegBox {",
      "  padding: 9px 10px; border-radius: 10px; background: #0e151d; border: 1px solid rgba(186, 204, 224, 0.15);",
      "  display: flex; flex-direction: column; gap: 7px;",
      "}",
      ".a2TierBtns { display: flex; gap: 5px; flex-wrap: wrap; }",
      ".a2MiniBtn {",
      "  padding: 4px 8px; border-radius: 7px; border: 1px solid rgba(186, 204, 224, 0.2);",
      "  background: #151e29; color: #c3cfdc; font: 600 11px/1 var(--font-mono);",
      "}",
      ".a2MiniBtn:hover, .a2MiniBtn.active { border-color: #e6a23c; color: #f7c774; background: rgba(54, 40, 18, 0.8); }",
      ".a2Range { width: 100%; accent-color: #e6a23c; cursor: pointer; }",
      ".a2Select {",
      "  width: 100%; padding: 6px 8px; border-radius: 8px; background: #0c1218;",
      "  border: 1px solid rgba(186, 204, 224, 0.22); color: #eef2f6; font: 600 12px/1.2 var(--font-ui);",
      "}",
      ".a2StackBar { height: 20px; border-radius: 8px; overflow: hidden; display: flex; border: 1px solid rgba(186, 204, 224, 0.2); background: #0a0f15; }",
      ".a2SegBom { background: #c46a34; height: 100%; }",
      ".a2SegLabor { background: #e6a23c; height: 100%; }",
      ".a2SegMargin { background: #38c98a; height: 100%; }",
      ".a2ChoiceBtn {",
      "  width: 100%; text-align: left; padding: 10px 12px; border-radius: 10px;",
      "  background: #121a24; border: 1px solid rgba(186, 204, 224, 0.2); color: #eef2f6;",
      "  display: flex; flex-direction: column; gap: 4px; transition: border-color 0.14s ease, background 0.14s ease;",
      "}",
      ".a2ChoiceBtn:hover { border-color: #e6a23c; background: #192431; }",
      ".a2MeterWrap { position: relative; height: 14px; border-radius: 99px; background: #0a0f15; border: 1px solid rgba(186, 204, 224, 0.2); overflow: hidden; }",
      ".a2MeterMark { position: absolute; top: 0; bottom: 0; left: 65%; width: 2px; background: #eef2f6; opacity: 0.7; }",
      ".a2PipRow { display: flex; gap: 5px; align-items: center; }",
      ".a2Pip { width: 12px; height: 8px; border-radius: 4px; background: #38c98a; border: 1px solid rgba(56, 201, 138, 0.6); }",
      ".a2Pip.spent { background: #1b222c; border-color: rgba(186, 204, 224, 0.18); }",
      "#act2PilotBanner {",
      "  position: fixed; top: 64px; left: 50%; transform: translateX(-50%); z-index: 26;",
      "  width: min(560px, calc(100vw - 24px)); padding: 11px 14px; border-radius: 12px;",
      "  background: rgba(14, 20, 28, 0.96); border: 1px solid rgba(230, 162, 60, 0.62);",
      "  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.62); display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;",
      "}",
      "#act2PilotBanner.hidden { display: none !important; }",
      "@media (max-width: 920px), (max-height: 460px) {",
      "  #act2Modal { padding: 6px; }",
      "  .a2Shell { height: calc(100vh - 12px); border-radius: 12px; }",
      "  .a2Top { padding: 8px 12px; }",
      "  .a2Title { font-size: 14px; }",
      "  .a2Tabs { padding: 6px 12px; }",
      "  .a2Tab { padding: 5px 9px; font-size: 11px; }",
      "  .a2Body { padding: 10px 12px; }",
      "  .a2Grid2, .a2Grid3, .a2Grid4, .a2Grid5 { grid-template-columns: 1fr; }",
      "  .a2Kpi b { font-size: 15px; }",
      "}"
    ].join("\n");
    document.head.appendChild(style);
  }

  function ensureModalDOM() {
    injectStyles();
    if (!document.getElementById("act2Modal")) {
      const modal = document.createElement("div");
      modal.id = "act2Modal";
      modal.className = "hidden";
      modal.innerHTML =
        '<div class="a2Shell">' +
          '<div class="a2Top">' +
            '<div>' +
              '<div class="a2Eyebrow">Act 2 | Garage Hustle, Home Depot Crew &amp; Seed Fundraising</div>' +
              '<h2 class="a2Title" id="a2HeaderTitle">Day-Labor Operations &amp; Investor Pitch Console</h2>' +
            '</div>' +
            '<div class="a2Badges">' +
              '<span class="a2Pill green" id="a2CashBadge">Cash: $2,400</span>' +
              '<span class="a2Pill amber" id="a2CrewBadge">Crew: 0/4</span>' +
              '<span class="a2Pill cyan" id="a2OwnerBadge">Founder: 100%</span>' +
              '<button id="btnCloseAct2" class="btnGhost" type="button" style="min-height:32px;padding:0 12px;font-size:12px;">Close [Esc]</button>' +
            '</div>' +
          '</div>' +
          '<div class="a2Tabs" id="a2Tabs">' +
            '<button class="a2Tab active" data-a2tab="lot" type="button">1. Home Depot Lot (6:30 AM)</button>' +
            '<button class="a2Tab" data-a2tab="floor" type="button">2. Garage Folding Tables</button>' +
            '<button class="a2Tab" data-a2tab="deck" type="button">3. Live Pitch Deck &amp; Metrics</button>' +
            '<button class="a2Tab" data-a2tab="pitch" type="button">4. Investor Pitch Room</button>' +
          '</div>' +
          '<div class="a2Body" id="a2Body"></div>' +
        '</div>';
      document.body.appendChild(modal);

      modal.querySelector("#btnCloseAct2").addEventListener("click", function () {
        toggleModal(false);
      });
      modal.querySelectorAll(".a2Tab[data-a2tab]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          activeTab = btn.getAttribute("data-a2tab");
          noticeMsg = null;
          render();
        });
      });
    }

    if (!document.getElementById("act2PilotBanner")) {
      const banner = document.createElement("div");
      banner.id = "act2PilotBanner";
      banner.className = "hidden";
      banner.innerHTML =
        '<div style="min-width:0;flex:1;">' +
          '<div class="a2Eyebrow">Act 2 Unlocked | Meridian Auto Pilot PO Signed</div>' +
          '<div id="act2PilotBannerText" style="font-size:12px;color:#eef2f6;margin-top:2px;">Meridian Auto is waiting on its pilot valves. Hit the 6:30 AM Home Depot parking lot for manual helpers and pitch investors to fund a real factory!</div>' +
        '</div>' +
        '<div style="display:flex;gap:6px;align-items:center;">' +
          '<button id="btnOpenAct2FromBanner" class="btnPrimary" type="button" style="min-height:34px;padding:0 12px;font-size:12px;">Open Act 2 Crew &amp; Funding</button>' +
          '<button id="btnDismissAct2Banner" class="btnGhost" type="button" style="min-height:34px;padding:0 10px;font-size:12px;">Later</button>' +
        '</div>';
      document.body.appendChild(banner);
      banner.querySelector("#btnOpenAct2FromBanner").addEventListener("click", function () {
        banner.classList.add("hidden");
        toggleModal(true, "lot");
      });
      banner.querySelector("#btnDismissAct2Banner").addEventListener("click", function () {
        banner.classList.add("hidden");
      });
    }
  }

  function getState() {
    if (!bridge) return null;
    const raw = bridge.getState();
    const ensured = ACT2.ensureAct2State(raw);
    if (!raw.act2) bridge.setState(ensured);
    return ensured;
  }

  function commitState(nextState, sfxKey) {
    if (!bridge) return;
    bridge.setState(nextState);
    if (sfxKey && bridge.playSfx) bridge.playSfx(sfxKey);
    syncGarageCrew3D(nextState);
    updateNavHighlight(nextState);
    render();
  }

  function updateNavHighlight(state) {
    const btn = document.getElementById("navAct2");
    if (!btn) return;
    const modalOpen = !document.getElementById("act2Modal").classList.contains("hidden");
    btn.classList.toggle("active", modalOpen);
    const shouldPulse = state && state.phase === "manufacturing" && (!state.act2 || (state.act2.crew.length === 0 && state.act2.closedRounds.length === 0));
    btn.classList.toggle("alert", !!shouldPulse && !modalOpen);
    // The banner's countdown comes from the live contract, never from fixed copy.
    const bannerText = document.getElementById("act2PilotBannerText");
    const deadline = state && root.EPIPHANY_WORLD ? root.EPIPHANY_WORLD.getDeadlines(state)[0] : null;
    if (bannerText && deadline) {
      bannerText.textContent = deadline.customer + ": " + deadline.done + "/" + deadline.total + " valves shipped. " + deadline.text +
        " Hit the 6:30 AM Home Depot parking lot for manual helpers and pitch investors to fund a real factory!";
    }
  }

  function actsLocked() { return SIM.getActsUnlocked() < 2; }

  function toggleModal(forceState, tabName) {
    if (actsLocked()) return;
    ensureModalDOM();
    const modal = document.getElementById("act2Modal");
    const shouldOpen = typeof forceState === "boolean" ? forceState : modal.classList.contains("hidden");
    if (tabName) activeTab = tabName;
    modal.classList.toggle("hidden", !shouldOpen);
    if (shouldOpen) {
      if (root.__EPIPHANY__ && root.__EPIPHANY__.save && root.__EPIPHANY__.save.closeDrawer) {
        root.__EPIPHANY__.save.closeDrawer();
      }
      const factoryModal = document.getElementById("factoryModal");
      if (factoryModal) factoryModal.classList.add("hidden");
      const banner = document.getElementById("act2PilotBanner");
      if (banner) banner.classList.add("hidden");
      if (document.pointerLockElement) document.exitPointerLock();
      const s = getState();
      if (s) {
        const poolRes = ACT2.depotPool(s);
        if (poolRes.ok) bridge.setState(poolRes.state);
      }
      render();
    }
    updateNavHighlight(bridge ? bridge.getState() : null);
  }

  // ===================== 3D Garage Folding-Table & Worker Silhouettes =====================
  function darkenHex(hexVal, factor) {
    const c = new root.THREE.Color(hexVal);
    c.multiplyScalar(factor);
    return c;
  }

  function disposeGroup3D(group) {
    if (!group) return;
    const geos = new Set();
    const mats = new Set();
    group.traverse(function (obj) {
      if (obj.geometry && !(obj.geometry.userData && obj.geometry.userData.sharedCrewTemplate)) {
        geos.add(obj.geometry);
      }
      if (obj.material) {
        if (Array.isArray(obj.material)) {
          obj.material.forEach(function (m) {
            if (m && !(m.userData && m.userData.sharedCrewTemplate)) mats.add(m);
          });
        } else if (!(obj.material.userData && obj.material.userData.sharedCrewTemplate)) {
          mats.add(obj.material);
        }
      }
    });
    geos.forEach(function (g) { g.dispose(); });
    mats.forEach(function (m) { m.dispose(); });
  }

  function buildFoldingTableStation3D(worker, stationId, unitCount) {
    const THREE = root.THREE;
    const g = new THREE.Group();
    g.name = "act2_station_" + stationId;

    const crewGlb = bridge && bridge.getCrewGlb ? bridge.getCrewGlb() : null;

    // Calibrated PBR materials for tabletop valves, shipping cartons, and fallback table
    const cardMat = new THREE.MeshStandardMaterial({ color: 0x6b4b2b, roughness: 0.90, metalness: 0.02, envMapIntensity: 0.20 });
    const tapeMat = new THREE.MeshStandardMaterial({ color: 0x9b794a, roughness: 0.56, metalness: 0.04, envMapIntensity: 0.24 });
    const metalMat = new THREE.MeshStandardMaterial({ color: 0xaab4bf, metalness: 0.88, roughness: 0.24, envMapIntensity: 0.85 });
    const brassMat = new THREE.MeshStandardMaterial({ color: 0xb68432, metalness: 0.90, roughness: 0.26, envMapIntensity: 0.85 });

    const glbTableSrc = crewGlb ? crewGlb.getObjectByName("prop_folding_table") : null;
    if (glbTableSrc) {
      const tblClone = glbTableSrc.clone(true);
      tblClone.position.set(0, 0, 0);
      g.add(tblClone);
      const binSrc = crewGlb.getObjectByName("prop_tool_bin");
      if (binSrc) {
        const binL = binSrc.clone(true);
        binL.position.set(-0.36, 0.764, -0.11);
        binL.rotation.y = 0.16;
        g.add(binL);
        const binR = binSrc.clone(true);
        binR.position.set(0.36, 0.764, -0.11);
        binR.rotation.y = -0.18;
        g.add(binR);
      }
      const drvSrc = crewGlb.getObjectByName("prop_torque_driver");
      if (drvSrc) {
        const drv = drvSrc.clone(true);
        drv.position.set(0.24, 0.772, 0.09);
        drv.rotation.set(0, -0.65, Math.PI * 0.5);
        g.add(drv);
      }
    } else {
      const topMat = new THREE.MeshStandardMaterial({ color: 0x525a64, roughness: 0.74, metalness: 0.06, envMapIntensity: 0.28 });
      const matPad = new THREE.MeshStandardMaterial({ color: 0x1c222b, roughness: 0.88, metalness: 0.04, envMapIntensity: 0.18 });
      const legMat = new THREE.MeshStandardMaterial({ color: 0x2a313a, roughness: 0.42, metalness: 0.82, envMapIntensity: 0.58 });
      const top = new THREE.Mesh(new THREE.BoxGeometry(1.06, 0.04, 0.54), topMat);
      top.position.set(0, 0.74, 0);
      top.castShadow = true;
      top.receiveShadow = true;
      g.add(top);
      const workMat = new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.008, 0.34), matPad);
      workMat.position.set(0, 0.764, 0.03);
      g.add(workMat);
      const legGeo = new THREE.CylinderGeometry(0.013, 0.013, 0.72, 8);
      [[-0.46, -0.20], [0.46, -0.20], [-0.46, 0.20], [0.46, 0.20]].forEach(function (lo) {
        const leg = new THREE.Mesh(legGeo, legMat);
        leg.position.set(lo[0], 0.36, lo[1]);
        g.add(leg);
      });
    }

    // Machined 6061-T6 aluminum ThermoLock housings & brass wax actuators sitting on the ESD work mat
    const valveGeo = new THREE.CylinderGeometry(0.030, 0.030, 0.062, 14);
    const coreGeo = new THREE.CylinderGeometry(0.014, 0.014, 0.038, 10);
    for (let v = 0; v < 3; v++) {
      const valve = new THREE.Mesh(valveGeo, metalMat);
      valve.position.set(-0.11 + v * 0.11, 0.798, 0.03);
      valve.castShadow = true;
      g.add(valve);
      const core = new THREE.Mesh(coreGeo, brassMat);
      core.position.set(-0.11 + v * 0.11, 0.832, 0.03);
      g.add(core);
    }

    // Stacked kraft corrugated shipping boxes neatly placed beside the outer right end (zero table overlap!)
    const boxCount = stationId === "pack_ship" ? Math.min(5, 2 + Math.floor((unitCount || 0) / 4)) : 2;
    const boxGeo = new THREE.BoxGeometry(0.26, 0.18, 0.22);
    const tapeGeo = new THREE.BoxGeometry(0.264, 0.008, 0.042);
    for (let b = 0; b < boxCount; b++) {
      const col = b % 2;
      const tier = Math.floor(b / 2);
      const bx = 0.69 + col * 0.02;
      const by = 0.09 + tier * 0.182;
      const bz = -0.11 + col * 0.23;
      const rot = b % 2 === 0 ? 0.06 : -0.08;
      const box = new THREE.Mesh(boxGeo, cardMat);
      box.position.set(bx, by, bz);
      box.rotation.y = rot;
      box.castShadow = true;
      box.receiveShadow = true;
      g.add(box);
      const tape = new THREE.Mesh(tapeGeo, tapeMat);
      tape.position.set(bx, by + 0.091, bz);
      tape.rotation.y = rot;
      g.add(tape);
    }

    // Blender-Sculpted Photorealistic Human Day-Laborer standing behind the folding table
    const archInfo = getWorkerArchetypeInfo(worker);
    const glbWorkerSrc = crewGlb ? crewGlb.getObjectByName(archInfo.node) : null;
    if (glbWorkerSrc) {
      const workerClone = glbWorkerSrc.clone(true);
      workerClone.position.set(0, 0, -0.50);
      workerClone.scale.setScalar(archInfo.scale);
      g.add(workerClone);

      const armL = findPivotByPrefix(workerClone, "arm_l");
      const armR = findPivotByPrefix(workerClone, "arm_r");
      const forearmL = findPivotByPrefix(workerClone, "forearm_l");
      const forearmR = findPivotByPrefix(workerClone, "forearm_r");
      const headPivot = findPivotByPrefix(workerClone, "head");

      // Pose sculpted human leaning naturally over the work mat driving fasteners on ThermoLock-82 valves
      if (armL) {
        armL.rotation.set(-0.42, 0.0, -0.10);
      }
      if (armR) {
        armR.rotation.set(-0.48, 0.0, 0.10);
      }
      if (forearmL) {
        forearmL.rotation.set(-0.16, 0.18, 0.0);
      }
      if (forearmR) {
        forearmR.rotation.set(-0.22, -0.18, 0.0);
      }
      if (headPivot) {
        headPivot.rotation.set(0.28, 0.0, 0.0);
      }

      animatedWorkers.push({
        leftArm: armL,
        rightArm: armR,
        leftForearm: forearmL,
        rightForearm: forearmR,
        head: headPivot,
        isGlb: true,
        phase: (worker && worker.id ? worker.id.charCodeAt(0) : 1) * 0.77 + Math.random() * 2.5
      });
    }

    return g;
  }

  function syncGarageCrew3D(state) {
    if (!bridge || !bridge.getScene || !root.THREE || actsLocked()) return;
    const scene = bridge.getScene();
    if (!scene) return;
    const s = ACT2.ensureAct2State(state);
    const glbReady = !!(bridge.getCrewGlb && bridge.getCrewGlb());
    const boxTier = Math.min(5, 2 + Math.floor((s.finishedUnits || 0) / 4));
    const sig = s.act2.crew.map(function (c) { return c.id + "@" + c.stationId; }).join("|") + "#b" + boxTier + "#g" + (glbReady ? 1 : 0);
    if (sig === last3DSignature && crew3DGroup) return;
    last3DSignature = sig;

    if (crew3DGroup) {
      scene.remove(crew3DGroup);
      disposeGroup3D(crew3DGroup);
      crew3DGroup = null;
    }
    animatedWorkers = [];

    if (s.act2.crew.length === 0) return;

    crew3DGroup = new root.THREE.Group();
    crew3DGroup.name = "act2_crew_props";
    s.act2.crew.forEach(function (worker) {
      const coord = STATION_COORDS[worker.stationId];
      if (!coord) return;
      const stationMesh = buildFoldingTableStation3D(worker, worker.stationId, s.finishedUnits || 0);
      stationMesh.position.set(coord.x, 0, coord.z);
      stationMesh.rotation.y = coord.rotY;
      crew3DGroup.add(stationMesh);
    });
    scene.add(crew3DGroup);
  }

  function tick3D(elapsed) {
    for (let i = 0; i < animatedWorkers.length; i++) {
      const w = animatedWorkers[i];
      const t = elapsed * 2.35 + w.phase;
      if (w.leftArm) {
        w.leftArm.rotation.x = (w.isGlb ? -0.42 : 0) + Math.sin(t) * 0.09;
      }
      if (w.rightArm) {
        w.rightArm.rotation.x = (w.isGlb ? -0.48 : 0) + Math.cos(t * 1.18) * 0.10;
      }
      if (w.leftForearm) {
        w.leftForearm.rotation.x = -0.16 + Math.sin(t * 1.3 + 0.5) * 0.09;
      }
      if (w.rightForearm) {
        w.rightForearm.rotation.x = -0.22 + Math.cos(t * 1.45) * 0.11;
      }
      if (w.head) {
        w.head.rotation.x = 0.28 + Math.sin(t * 0.52) * 0.05;
        w.head.rotation.y = Math.sin(t * 0.37) * 0.12;
      }
    }
  }

  // ===================== Tab Renderers =====================

  function renderNoticeHtml() {
    if (!noticeMsg) return "";
    return '<div class="a2Notice ' + esc(noticeMsg.tone || "") + '">' +
      '<span>' + esc(noticeMsg.text) + '</span>' +
      '<button class="a2MiniBtn" data-a2act="clear_notice" type="button">Dismiss</button>' +
    '</div>';
  }

  function renderLotTab(state) {
    const pool = state.act2.dailyPool || [];
    const crewCount = state.act2.crew.length;

    const headerHtml =
      '<div class="a2HeaderBar">' +
        '<div>' +
          '<div class="a2Eyebrow">6:30 AM | Home Depot Parking Lot (8 Mile &amp; Woodward)</div>' +
          '<div style="font-size:13px;color:#dbe4ef;margin-top:3px;">Negotiate daily cash wages with local day-laborers and off-shift tradesmen. Lowballing risks walk-offs or high scrap; fair and premium pay lifts reliability.</div>' +
        '</div>' +
        '<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">' +
          '<span class="a2Pill amber">Folding Tables Filled: ' + crewCount + ' / ' + ACT2.MAX_GARAGE_STATIONS + '</span>' +
          '<button class="btnPrimary" data-a2act="enter_depot_lot" id="btnDriveToDepotLot" type="button" style="min-height:34px;font-size:12px;padding:0 13px;">Drive to Home Depot Lot (3D)</button>' +
          '<button class="btnGhost" data-a2act="refresh_lot" type="button" style="min-height:34px;font-size:12px;">Refresh Lot</button>' +
        '</div>' +
      '</div>';

    const cardsHtml = pool.map(function (c) {
      const minOffer = Math.max(10, Math.round(c.askRate * 0.72));
      const maxOffer = Math.round(c.askRate * 1.28);
      const currentOffer = typeof wageDrafts[c.id] === "number"
        ? wageDrafts[c.id]
        : (c.counterRate || c.askRate);
      const lowRate = Math.max(10, Math.round(c.askRate * 0.82));
      const fairRate = c.counterRate || c.askRate;
      const premRate = Math.round(c.askRate * 1.14);

      const statusBadge = c.status === "hired"
        ? '<span class="a2Pill green">HIRED ON CREW</span>'
        : c.status === "walked"
          ? '<span class="a2Pill danger">WALKED OFF</span>'
          : c.status === "countered"
            ? '<span class="a2Pill amber">COUNTER: $' + c.counterRate + '/hr</span>'
            : '<span class="a2Pill cyan">ASK: $' + c.askRate + '/hr</span>';

      const speedPct = Math.min(100, Math.round((c.unitsPerHour / 3.8) * 100));
      const qualPct = Math.min(100, Math.round(c.qualityPct));
      const relPct = Math.min(100, Math.round(c.reliabilityPct));
      const prefStation = ACT2.GARAGE_STATIONS.find(function (st) { return st.id === c.preferredStation; });

      const disabled = c.status === "hired" || c.status === "walked" || crewCount >= ACT2.MAX_GARAGE_STATIONS;

      return '<div class="a2Card ' + (c.status === "hired" ? "green" : c.status === "walked" ? "dim" : "") + '">' +
        '<div class="a2Row">' +
          '<div>' +
            '<div style="font-size:15px;font-weight:700;color:#eef2f6;">' + esc(c.name) + '</div>' +
            '<div style="font-size:12px;color:#9fb0c2;">' + esc(c.archetype) + '</div>' +
          '</div>' +
          statusBadge +
        '</div>' +
        '<div style="display:flex;gap:5px;flex-wrap:wrap;">' +
          c.traits.map(function (t) { return '<span class="a2Pill">' + esc(t) + '</span>'; }).join("") +
          (prefStation ? '<span class="a2Pill amber">Best: ' + esc(prefStation.shortName) + '</span>' : '') +
        '</div>' +
        '<div class="a2StatBars">' +
          '<div class="a2StatItem">' +
            '<div class="a2StatTop"><span>Speed</span><strong>' + c.unitsPerHour.toFixed(1) + ' u/hr</strong></div>' +
            '<div class="a2Track"><div class="a2Fill cyan" style="width:' + speedPct + '%"></div></div>' +
          '</div>' +
          '<div class="a2StatItem">' +
            '<div class="a2StatTop"><span>Quality</span><strong>' + c.qualityPct.toFixed(1) + '%</strong></div>' +
            '<div class="a2Track"><div class="a2Fill ' + (c.qualityPct >= 95 ? "green" : c.qualityPct < 88 ? "danger" : "") + '" style="width:' + qualPct + '%"></div></div>' +
          '</div>' +
          '<div class="a2StatItem">' +
            '<div class="a2StatTop"><span>Reliable</span><strong>' + c.reliabilityPct + '%</strong></div>' +
            '<div class="a2Track"><div class="a2Fill ' + (c.reliabilityPct >= 92 ? "green" : c.reliabilityPct < 80 ? "danger" : "") + '" style="width:' + relPct + '%"></div></div>' +
          '</div>' +
        '</div>' +
        '<div class="a2Quote">&ldquo;' + esc(c.lastQuote) + '&rdquo; - ' + esc(c.bio) + '</div>' +
        (c.status === "hired"
          ? '<div class="a2Row"><span style="font-size:12px;color:#38c98a;">Assigned to your garage folding-table crew.</span><button class="btnGhost" data-a2act="go_floor" type="button" style="min-height:32px;font-size:11px;padding:0 10px;">Manage Station</button></div>'
          : c.status === "walked"
            ? '<div style="font-size:11px;color:#e08c84;">Walked away after lowball offer. Pick another worker or refresh the morning lot.</div>'
            : '<div class="a2NegBox">' +
                '<div class="a2Row">' +
                  '<div class="a2TierBtns">' +
                    '<button class="a2MiniBtn ' + (currentOffer <= lowRate ? "active" : "") + '" data-a2act="set_wage" data-id="' + c.id + '" data-val="' + lowRate + '" type="button">Lowball $' + lowRate + '</button>' +
                    '<button class="a2MiniBtn ' + (currentOffer === fairRate ? "active" : "") + '" data-a2act="set_wage" data-id="' + c.id + '" data-val="' + fairRate + '" type="button">Fair $' + fairRate + '</button>' +
                    '<button class="a2MiniBtn ' + (currentOffer >= premRate ? "active" : "") + '" data-a2act="set_wage" data-id="' + c.id + '" data-val="' + premRate + '" type="button">Premium $' + premRate + '</button>' +
                  '</div>' +
                  '<span style="font:700 12px/1 var(--font-mono);color:#f7c774;" id="wageReadout_' + c.id + '">$' + currentOffer + '/hr ($' + (currentOffer * ACT2.SHIFT_HOURS) + '/shift)</span>' +
                '</div>' +
                '<input class="a2Range" type="range" min="' + minOffer + '" max="' + maxOffer + '" step="1" value="' + currentOffer + '" data-a2wage="' + c.id + '">' +
                '<button class="btnPrimary" data-a2act="negotiate_hire" data-id="' + c.id + '" type="button" ' + (disabled ? "disabled" : "") + ' style="width:100%;min-height:36px;font-size:12px;">' +
                  (crewCount >= ACT2.MAX_GARAGE_STATIONS ? "Garage Full (4/4 Tables)" : ("Offer $" + currentOffer + "/hr &amp; Hire for Shift")) +
                '</button>' +
              '</div>') +
      '</div>';
    }).join("");

    return headerHtml + '<div class="a2Grid2">' + cardsHtml + '</div>';
  }

  function renderFloorTab(state) {
    const proj = ACT2.getCrewProjection(state);
    const shiftDoneToday = !!(state.act2 && state.act2.lastShiftDay === state.day);
    const smallKitCost = SIM.getKitUnitCost(state, 12);
    const bulkKitCost = SIM.getKitUnitCost(state, 25);
    const report = state.act2.lastShiftReport;
    const funded = state.act2.closedRounds.length > 0 || state.cash >= 15000;

    const kpiHtml =
      '<div class="a2Grid5" style="margin-bottom:12px;">' +
        '<div class="a2Kpi amber"><span>Assigned Crew</span><b>' + proj.headcount + ' / ' + ACT2.MAX_GARAGE_STATIONS + '</b><small>Cramped 2-car garage</small></div>' +
        '<div class="a2Kpi cyan"><span>Est. Shift Output</span><b>' + proj.projectedUnits + ' u/shift</b><small>8-hour folding-table run</small></div>' +
        '<div class="a2Kpi"><span>Daily Cash Payroll</span><b>' + fmtMoney(proj.dailyWages) + '</b><small>' + (proj.laborCostPerUnit > 0 ? ("$" + proj.laborCostPerUnit + "/unit labor") : "No active helpers") + '</small></div>' +
        '<div class="a2Kpi ' + (proj.estFpyPct >= 95 ? "green" : "amber") + '"><span>Est. Shift FPY</span><b>' + proj.estFpyPct + '%</b><small>' + (proj.hasQcCover ? "2.0 bar Leak QC active" : "No Leak QC cover!") + '</small></div>' +
        '<div class="a2Kpi green"><span>Kits / Finished</span><b>' + state.rawKits + ' / ' + state.finishedUnits + '</b><small>Total shipped: ' + state.totalShipped + '</small></div>' +
      '</div>';

    const stationsHtml = ACT2.GARAGE_STATIONS.map(function (st) {
      const w = proj.stationMap[st.id] || null;
      if (!w) {
        return '<div class="a2Card">' +
          '<div class="a2Row">' +
            '<div>' +
              '<div style="font-size:14px;font-weight:700;color:#eef2f6;">' + esc(st.name) + '</div>' +
              '<div style="font-size:11px;color:#798798;">' + esc(st.positionHint) + '</div>' +
            '</div>' +
            '<span class="a2Pill">EMPTY TABLE</span>' +
          '</div>' +
          '<div style="font-size:12px;color:#9fb0c2;">' + esc(st.role) + '</div>' +
          '<div style="font:600 11px/1.3 var(--font-mono);color:#f7c774;">' + esc(st.bonusSummary) + '</div>' +
          '<button class="btnGhost" data-a2act="go_lot" type="button" style="width:100%;min-height:34px;font-size:12px;margin-top:auto;">Recruit Helper at Home Depot Lot</button>' +
        '</div>';
      }

      const optsHtml = ACT2.GARAGE_STATIONS.map(function (targetSt) {
        return '<option value="' + targetSt.id + '" ' + (targetSt.id === st.id ? "selected" : "") + '>' + esc(targetSt.name) + '</option>';
      }).join("");

      const fitBadge = w.stationId === w.preferredStation
        ? '<span class="a2Pill green">IDEAL FIT (+12%)</span>'
        : '<span class="a2Pill">CROSS-TRAINED</span>';

      return '<div class="a2Card ' + (w.w2Converted ? "green" : "amber") + '">' +
        '<div class="a2Row">' +
          '<div>' +
            '<div style="font-size:14px;font-weight:700;color:#eef2f6;">' + esc(st.name) + '</div>' +
            '<div style="font-size:11px;color:#f7c774;">' + esc(w.name) + ' | ' + esc(w.archetype) + '</div>' +
          '</div>' +
          (w.w2Converted ? '<span class="a2Pill green">W-2 FULL-TIME</span>' : '<span class="a2Pill amber">$' + w.agreedRate + '/hr ($' + (w.agreedRate * 8) + '/d)</span>') +
        '</div>' +
        '<div style="display:flex;gap:5px;flex-wrap:wrap;">' +
          fitBadge +
          '<span class="a2Pill cyan">' + w.unitsPerHour.toFixed(1) + ' u/hr</span>' +
          '<span class="a2Pill ' + (w.qualityPct >= 95 ? "green" : w.qualityPct < 88 ? "danger" : "") + '">Qual ' + w.qualityPct.toFixed(1) + '%</span>' +
          '<span class="a2Pill">Rel ' + w.reliabilityPct + '%</span>' +
          '<span class="a2Pill">Shifts: ' + w.shiftsWorked + '</span>' +
        '</div>' +
        '<div style="font-size:11px;color:#9fb0c2;">' + esc(st.bonusSummary) + '</div>' +
        '<div class="a2Row" style="margin-top:auto;">' +
          '<select class="a2Select" data-a2assign="' + w.id + '" style="flex:1;min-width:160px;">' + optsHtml + '</select>' +
          (!w.w2Converted && (w.w2Requested || (funded && w.shiftsWorked >= 1))
            ? '<button class="btnGhost btnEmerald" data-a2act="convert_w2" data-id="' + w.id + '" type="button" style="min-height:32px;font-size:11px;padding:0 10px;">Hire W-2 ($600)</button>'
            : '') +
          '<button class="btnGhost" data-a2act="dismiss_worker" data-id="' + w.id + '" type="button" style="min-height:32px;font-size:11px;padding:0 10px;">Release</button>' +
        '</div>' +
      '</div>';
    }).join("");

    const activePoHtml = state.activeContract
      ? '<span class="a2Pill amber">Active PO: ' + esc(state.activeContract.title) + ' (' + state.activeContract.shipped + '/' + state.activeContract.qty + ' shipped)</span>'
      : '<span class="a2Pill">No active PO (sign in Factory [Tab])</span>';

    const actionBarHtml =
      '<div class="a2Card amber" style="margin-top:12px;">' +
        '<div class="a2Row">' +
          '<div>' +
            '<div style="font-size:14px;font-weight:700;color:#eef2f6;">Execute Manual Garage Production Shift</div>' +
            '<div style="font-size:12px;color:#9fb0c2;margin-top:2px;">Consumes raw 20-part kits, pays day-labor wages in cash, runs 7 AM attendance &amp; QC checks, and builds real ThermoLock-82 units into inventory.</div>' +
          '</div>' +
          activePoHtml +
        '</div>' +
        '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">' +
          '<button class="btnPrimary" data-a2act="run_shift" type="button" ' + (proj.headcount === 0 || shiftDoneToday ? "disabled" : "") + ' title="' + (shiftDoneToday ? "The crew already worked today\'s shift. Sleep to start the next day." : proj.headcount === 0 ? "Hire at least one helper first." : "") + '" style="min-height:40px;">' + (shiftDoneToday ? "Crew Shift Done Today | Sleep for the Next" : "Run Garage Crew Shift (8h | " + fmtMoney(proj.dailyWages) + " Payroll)") + '</button>' +
          '<button class="btnGhost" data-a2act="buy_kits" data-qty="12" type="button" style="min-height:38px;font-size:12px;">Order 12 Kits ($' + (smallKitCost * 12) + ')</button>' +
          '<button class="btnGhost" data-a2act="buy_kits" data-qty="25" type="button" style="min-height:38px;font-size:12px;">Bulk 25 MOQ ($' + (bulkKitCost * 25) + ')</button>' +
          (state.activeContract && state.finishedUnits > 0
            ? '<button class="btnGhost btnEmerald" data-a2act="ship_ready" type="button" style="min-height:38px;font-size:12px;">Ship ' + Math.min(state.finishedUnits, state.activeContract.qty - state.activeContract.shipped) + ' Ready Units to ' + esc(state.activeContract.customer) + '</button>'
            : '') +
        '</div>' +
      '</div>';

    let reportHtml = "";
    if (report) {
      reportHtml =
        '<div class="a2Card" style="margin-top:12px;">' +
          '<div class="a2Row">' +
            '<strong style="font-size:13px;color:#eef2f6;">Last Shift Report (Shift #' + report.shiftNum + ' | Day ' + report.day + ')</strong>' +
            '<span class="a2Pill green">+' + report.unitsBuilt + ' Built | ' + report.scrapUnits + ' Scrap | FPY ' + report.fpyPct + '% | Wages ' + fmtMoney(report.wagesPaid) + '</span>' +
          '</div>' +
          '<div style="font-size:12px;color:#b2becb;">Crew Present: ' + (report.presentNames.length ? esc(report.presentNames.join(", ")) : "None") +
            (report.noShowNames.length ? (' | No-Shows: <strong style="color:#f28b82;">' + esc(report.noShowNames.join(", ")) + '</strong>') : '') +
          '</div>' +
          (report.events && report.events.length
            ? '<div style="display:flex;flex-direction:column;gap:5px;">' +
                report.events.map(function (ev) {
                  const cls = ev.severity === "good" ? "green" : ev.severity === "danger" ? "danger" : "amber";
                  return '<div class="a2Quote"><span class="a2Pill ' + cls + '" style="margin-right:6px;">' + esc(ev.type.toUpperCase()) + '</span>' + esc(ev.text) + '</div>';
                }).join("") +
              '</div>'
            : '') +
        '</div>';
    }

    return kpiHtml + '<div class="a2Grid2">' + stationsHtml + '</div>' + actionBarHtml + reportHtml;
  }

  function buildCapTableSvg(capTable) {
    const slices = [
      { label: "Founder", pct: capTable.founderPct, color: "#e6a23c" }
    ];
    const palette = ["#38c98a", "#57bce8", "#a98cf2", "#f28b82"];
    (capTable.investorHolders || []).forEach(function (h, idx) {
      slices.push({ label: h.name, pct: h.equityPct, color: palette[idx % palette.length] });
    });

    const r = 44;
    const circ = 2 * Math.PI * r;
    let offset = 0;
    const circles = slices.map(function (sl) {
      const len = (Math.max(0, sl.pct) / 100) * circ;
      const str = '<circle cx="56" cy="56" r="' + r + '" fill="none" stroke="' + sl.color + '" stroke-width="14" stroke-dasharray="' + len.toFixed(1) + ' ' + circ.toFixed(1) + '" stroke-dashoffset="' + (-offset).toFixed(1) + '" transform="rotate(-90 56 56)"/>';
      offset += len;
      return str;
    }).join("");

    return '<svg width="112" height="112" viewBox="0 0 112 112" style="flex-shrink:0;">' +
      '<circle cx="56" cy="56" r="' + r + '" fill="none" stroke="#1b2430" stroke-width="14"/>' +
      circles +
      '<text x="56" y="53" text-anchor="middle" fill="#eef2f6" font-family="monospace" font-size="14" font-weight="700">' + capTable.founderPct.toFixed(1) + '%</text>' +
      '<text x="56" y="67" text-anchor="middle" fill="#8b99ab" font-family="monospace" font-size="9">FOUNDER</text>' +
    '</svg>';
  }

  function renderDeckTab(state) {
    const m = ACT2.buildPitchMetrics(state);
    const bomPct = m.aspUsd > 0 ? Math.min(80, Math.round((m.bomUnitCostUsd / m.aspUsd) * 100)) : 40;
    const laborPct = m.aspUsd > 0 ? Math.min(100 - bomPct, Math.round((m.directLaborUnitUsd / m.aspUsd) * 100)) : 15;
    const marginPctBar = Math.max(0, 100 - bomPct - laborPct);
    const scaleCogsPct = m.aspUsd > 0 ? Math.min(80, Math.round((m.projectedCncCogsUsd / m.aspUsd) * 100)) : 18;
    const scaleMarginBar = Math.max(0, 100 - scaleCogsPct);

    const topKpis =
      '<div class="a2Grid4" style="margin-bottom:12px;">' +
        '<div class="a2Kpi ' + (m.readinessScore >= 60 ? "green" : "amber") + '">' +
          '<span>Investor Readiness</span>' +
          '<b>' + m.readinessScore + ' / 100</b>' +
          '<small>' + (m.readinessScore >= 60 ? "VC &amp; Angel ready" : m.readinessScore >= 35 ? "SBA &amp; F&amp;F ready" : "Ship pilot units first") + '</small>' +
        '</div>' +
        '<div class="a2Kpi amber">' +
          '<span>Pre-Money Valuation</span>' +
          '<b>' + fmtK(m.preMoneyLowUsd) + ' - ' + fmtK(m.preMoneyHighUsd) + '</b>' +
          '<small>Driven live by shipped traction</small>' +
        '</div>' +
        '<div class="a2Kpi green">' +
          '<span>Trailing Rev / Run-Rate</span>' +
          '<b>' + fmtMoney(m.trailing30dRevenueUsd) + ' / ' + fmtK(m.annualizedRunRateUsd) + '</b>' +
          '<small>' + m.unitsShipped + ' shipped | ' + m.backlogUnits + ' PO backlog</small>' +
        '</div>' +
        '<div class="a2Kpi ' + (m.runwayDays < 15 ? "danger" : "cyan") + '">' +
          '<span>Cash &amp; Runway</span>' +
          '<b>' + fmtMoney(m.cashOnHandUsd) + ' | ' + (m.runwayDays >= 999 ? "Stable" : (m.runwayDays + "d")) + '</b>' +
          '<small>Daily burn: ' + fmtMoney(m.dailyBurnUsd) + '/day</small>' +
        '</div>' +
      '</div>';

    const unitEconCard =
      '<div class="a2Card amber">' +
        '<div class="a2Row">' +
          '<strong style="font-size:14px;color:#eef2f6;">Live Unit Economics (Per ThermoLock-82)</strong>' +
          '<span class="a2Pill green">Gross Margin: ' + m.grossMarginPct + '%</span>' +
        '</div>' +
        '<div class="a2Grid3">' +
          '<div class="a2Kpi"><span>Live ASP</span><b>$' + m.aspUsd + '</b><small>Active OEM price</small></div>' +
          '<div class="a2Kpi amber"><span>Manual COGS</span><b>$' + Math.round(m.manualCogsUsd) + '</b><small>$' + m.bomUnitCostUsd + ' BOM + $' + m.directLaborUnitUsd + ' labor</small></div>' +
          '<div class="a2Kpi green"><span>Contribution</span><b>$' + Math.round(m.contributionMarginUsd) + '/u</b><small>Scale CNC: $' + m.projectedCncCogsUsd + ' COGS</small></div>' +
        '</div>' +
        '<div style="font-size:11px;color:#9fb0c2;margin-top:2px;">Today: Manual Garage Folding Tables (BOM ' + bomPct + '% | Labor ' + laborPct + '% | Margin ' + marginPctBar + '%)</div>' +
        '<div class="a2StackBar">' +
          '<div class="a2SegBom" style="width:' + bomPct + '%"></div>' +
          '<div class="a2SegLabor" style="width:' + laborPct + '%"></div>' +
          '<div class="a2SegMargin" style="width:' + marginPctBar + '%"></div>' +
        '</div>' +
        '<div style="font-size:11px;color:#9fb0c2;">Projected CNC + Cast Scale ($' + m.projectedCncCogsUsd + ' COGS | ' + m.scaleGrossMarginPct + '% Gross Margin)</div>' +
        '<div class="a2StackBar">' +
          '<div class="a2SegBom" style="width:' + scaleCogsPct + '%"></div>' +
          '<div class="a2SegMargin" style="width:' + scaleMarginBar + '%"></div>' +
        '</div>' +
      '</div>';

    const qualityCard =
      '<div class="a2Card">' +
        '<div class="a2Row">' +
          '<strong style="font-size:14px;color:#eef2f6;">Manufacturing Quality &amp; Traction</strong>' +
          '<span class="a2Pill ' + (m.fpyPct >= 95 ? "green" : "amber") + '">FPY: ' + m.fpyPct + '%</span>' +
        '</div>' +
        '<div class="a2Grid2">' +
          '<div class="a2Kpi green"><span>First-Pass Yield</span><b>' + m.fpyPct + '%</b><small>Process CpK: ' + m.cpk + '</small></div>' +
          '<div class="a2Kpi cyan"><span>On-Time Delivery</span><b>' + m.onTimeDeliveryPct + '%</b><small>Defect rate: ' + m.ppmDefectRate + ' PPM</small></div>' +
          '<div class="a2Kpi"><span>Signed PO Backlog</span><b>' + m.backlogUnits + ' units</b><small>Backlog value: ' + fmtMoney(m.backlogValueUsd) + '</small></div>' +
          '<div class="a2Kpi ' + (m.customerConcentrationPct >= 80 ? "amber" : "green") + '"><span>Meridian Share</span><b>' + m.customerConcentrationPct + '%</b><small>' + (m.customerConcentrationPct >= 80 ? "High concentration risk" : "Diversified pipeline") + '</small></div>' +
        '</div>' +
        '<div class="a2Quote">All figures pull directly from live garage inventory, shifts, and Meridian Auto purchase orders in sim.js. Investors audit these numbers during pitch grilling.</div>' +
      '</div>';

    const workingCapCard =
      '<div class="a2Card">' +
        '<div class="a2Row">' +
          '<strong style="font-size:14px;color:#eef2f6;">Working Capital, Net-30 AR &amp; Burn</strong>' +
          '<span class="a2Pill cyan">AR Pending: ' + fmtMoney(m.pendingArUsd) + '</span>' +
        '</div>' +
        '<div class="a2Grid2">' +
          '<div class="a2Kpi green"><span>Bank Cash</span><b>' + fmtMoney(m.cashOnHandUsd) + '</b><small>Immediate liquidity</small></div>' +
          '<div class="a2Kpi amber"><span>Net-30 Accounts Rec.</span><b>' + fmtMoney(m.pendingArUsd) + '</b><small>Unpaid OEM invoices</small></div>' +
          '<div class="a2Kpi"><span>Crew + Debt Burn</span><b>' + fmtMoney(m.dailyBurnUsd) + '/d</b><small>Crew wages: ' + fmtMoney(m.dailyCrewWagesUsd) + '/d</small></div>' +
          '<div class="a2Kpi"><span>Total Debt Balance</span><b>' + fmtMoney(m.totalDebtUsd) + '</b><small>OEM Rebate: $' + m.capTable.oemRebatePerUnit + '/u</small></div>' +
        '</div>' +
        '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:auto;">' +
          '<button class="btnPrimary" data-a2act="go_pitch" type="button" style="flex:1;min-height:36px;font-size:12px;">Enter Investor Pitch Room</button>' +
        '</div>' +
      '</div>';

    const ct = m.capTable;
    const holdersHtml = (ct.investorHolders || []).length === 0
      ? '<div style="font-size:12px;color:#9fb0c2;">100% Founder Owned. No equity dilution yet.</div>'
      : ct.investorHolders.map(function (h) {
          return '<div class="a2Row" style="font-size:12px;padding:4px 0;border-bottom:1px solid rgba(186,204,224,0.1);">' +
            '<span>' + esc(h.name) + ' (' + fmtK(h.investedUsd) + ')</span>' +
            '<strong style="font-family:var(--font-mono);color:#38c98a;">' + h.equityPct.toFixed(1) + '%</strong>' +
          '</div>';
        }).join("");

    const leaseBlock = m.act3FactoryLeaseSigned
      ? '<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">' +
          '<div class="a2Pill green" style="padding:6px 10px;">ACT 3 INDUSTRIAL FACTORY LEASE SIGNED (STAGE 2+ ACTIVE)</div>' +
          '<button class="btnPrimary btnEmerald" data-a2act="enter_factory_floor" type="button" style="min-height:34px;font-size:12px;">Enter Act 3+ Factory Floor</button>' +
        '</div>'
      : m.act3FactoryLeaseUnlocked
        ? '<button class="btnPrimary btnEmerald" data-a2act="sign_act3_lease" type="button" style="width:100%;min-height:36px;font-size:12px;">Sign Act 3 Industrial Factory Lease ($12,000 Deposit)</button>'
        : '<div style="font-size:11px;color:#9fb0c2;">Close any Act 2 funding round to unlock the Act 3 Industrial Factory Lease.</div>';

    const capTableCard =
      '<div class="a2Card ' + (m.act3FactoryLeaseUnlocked ? "green" : "") + '">' +
        '<div class="a2Row">' +
          '<strong style="font-size:14px;color:#eef2f6;">Live Cap Table &amp; Capital Raised</strong>' +
          '<span class="a2Pill amber">Total Raised: ' + fmtMoney(ct.totalRaisedUsd) + '</span>' +
        '</div>' +
        '<div style="display:flex;gap:14px;align-items:center;flex-wrap:wrap;">' +
          buildCapTableSvg(ct) +
          '<div style="flex:1;min-width:180px;display:flex;flex-direction:column;gap:5px;">' +
            '<div class="a2Row" style="font-size:12px;"><span>Founder Equity</span><strong style="font-family:var(--font-mono);color:#f7c774;">' + ct.founderPct.toFixed(1) + '%</strong></div>' +
            holdersHtml +
            '<div class="a2Row" style="font-size:11px;color:#9fb0c2;margin-top:4px;"><span>Non-Dilutive Debt/Adv:</span><strong>' + fmtMoney(ct.totalDebtRaisedUsd + ct.oemAdvanceRaisedUsd) + '</strong></div>' +
          '</div>' +
        '</div>' +
        leaseBlock +
      '</div>';

    return topKpis +
      '<div class="a2Grid2" style="margin-bottom:12px;">' + unitEconCard + qualityCard + '</div>' +
      '<div class="a2Grid2">' + workingCapCard + capTableCard + '</div>';
  }

  function renderPitchTab(state) {
    const m = ACT2.buildPitchMetrics(state);
    const sess = state.act2.pitchSession;
    const closedIds = new Set((state.act2.closedRounds || []).map(function (r) { return r.investorId; }));

    // Funding Source Cards (compact 5-across strip when a pitch room session is open so Term Sheet fits 100% above fold!)
    const compact = !!sess;
    const investorCards = ACT2.INVESTORS.map(function (inv) {
      const isClosed = closedIds.has(inv.id);
      const isActive = sess && sess.investorId === inv.id && (sess.status === "grilling" || sess.status === "term_sheet");
      const meetsBar = m.readinessScore >= inv.minReadiness;
      return '<div class="a2Card ' + (compact ? "a2InvCompact " : "") + (isClosed ? "green" : isActive ? "amber" : "") + '">' +
        '<div class="a2Row">' +
          '<strong style="font-size:' + (compact ? "12px" : "13px") + ';color:#eef2f6;">' + esc(compact ? inv.shortName : inv.name) + '</strong>' +
          '<span class="a2Pill ' + (isClosed ? "green" : inv.baseEquityPct === 0 ? "cyan" : "amber") + '">' + esc(inv.badge) + '</span>' +
        '</div>' +
        (compact
          ? '<div style="font-size:10px;color:#9fb0c2;line-height:1.3;">' + esc(inv.instrument) + '</div>'
          : '<div style="font-size:11px;color:#9fb0c2;line-height:1.4;">' + esc(inv.mandate) + '</div>') +
        '<div class="a2Row" style="margin-top:auto;">' +
          '<span class="a2Pill ' + (meetsBar ? "green" : "amber") + '">Bar ' + inv.minReadiness + '</span>' +
          '<button class="' + (isActive ? "btnPrimary" : "btnGhost") + '" data-a2act="start_pitch" data-id="' + inv.id + '" type="button" ' + (isClosed ? "disabled" : "") + ' style="min-height:28px;padding:0 9px;font-size:11px;">' +
            (isClosed ? "Closed" : isActive ? "Active" : "Pitch") +
          '</button>' +
        '</div>' +
      '</div>';
    }).join("");

    let stageHtml = "";
    if (!sess) {
      stageHtml =
        '<div class="a2Card amber" style="margin-top:12px;">' +
          '<div class="a2Row">' +
            '<div>' +
              '<div class="a2Eyebrow">Interactive 4-Round Investor Grilling &amp; Term Sheet Room</div>' +
              '<div style="font-size:14px;font-weight:700;color:#eef2f6;margin-top:3px;">Pick a funding source above to enter the pitch room.</div>' +
              '<div style="font-size:12px;color:#9fb0c2;margin-top:4px;">Answer 4 tough questions grounded in your live sim.js metrics. Hit Conviction 65+ to receive a negotiable Term Sheet, counter-offer on valuation/equity or APR, and wire capital to unlock Act 3!</div>' +
            '</div>' +
            '<span class="a2Pill green">Live Readiness: ' + m.readinessScore + '/100</span>' +
          '</div>' +
        '</div>';
    } else if (sess.status === "grilling") {
      const inv = ACT2.INVESTORS.find(function (x) { return x.id === sess.investorId; });
      const q = inv.questions[sess.roundIndex];
      const convColor = sess.conviction >= ACT2.CONVICTION_TERM_SHEET_MIN ? "green" : sess.conviction < 35 ? "danger" : "";

      const choicesHtml = q.options.map(function (opt, idx) {
        let hintTag = '<span class="a2Pill">DISCIPLINED ANSWER</span>';
        if (opt.kind === "metric_proof") {
          const actual = Number(m[opt.metricKey] || 0);
          const passes = actual >= opt.threshold;
          hintTag = '<span class="a2Pill ' + (passes ? "green" : "danger") + '">AUDITED METRIC (' + (passes ? "PASSES" : "BELOW BAR") + ')</span>';
        } else if (opt.kind === "bluff") {
          hintTag = '<span class="a2Pill amber">BOLD CLAIM (DD RISK)</span>';
        }
        return '<button class="a2ChoiceBtn" data-a2act="answer_q" data-idx="' + idx + '" type="button">' +
          '<div class="a2Row"><strong style="font-size:13px;">' + esc(opt.label) + '</strong>' + hintTag + '</div>' +
        '</button>';
      }).join("");

      const transcriptHtml = sess.transcript.length === 0 ? "" :
        '<div style="display:flex;flex-direction:column;gap:6px;margin-top:6px;">' +
          sess.transcript.slice().reverse().map(function (t) {
            const cls = t.delta > 0 ? "green" : "danger";
            return '<div class="a2Quote">' +
              '<div class="a2Row" style="margin-bottom:3px;">' +
                '<strong style="color:#eef2f6;">Round ' + t.round + ': ' + esc(t.topic) + '</strong>' +
                '<span class="a2Pill ' + cls + '">' + esc(t.verdictTag) + ' (' + (t.delta >= 0 ? "+" : "") + t.delta + ')</span>' +
              '</div>' +
              '<div>&ldquo;' + esc(t.reply) + '&rdquo;</div>' +
            '</div>';
          }).join("") +
        '</div>';

      stageHtml =
        '<div class="a2Card amber" style="margin-top:12px;">' +
          '<div class="a2Row">' +
            '<div>' +
              '<div class="a2Eyebrow">Live Pitch Session | Round ' + (sess.roundIndex + 1) + ' of ' + sess.totalRounds + '</div>' +
              '<div style="font-size:16px;font-weight:700;color:#eef2f6;">' + esc(inv.name) + '</div>' +
            '</div>' +
            '<div style="display:flex;gap:8px;align-items:center;">' +
              '<span class="a2Pill ' + (sess.conviction >= 65 ? "green" : "amber") + '">Conviction: ' + sess.conviction + ' / 100 (Need 65+)</span>' +
              '<button class="btnGhost" data-a2act="abandon_pitch" type="button" style="min-height:30px;padding:0 10px;font-size:11px;">Leave Room</button>' +
            '</div>' +
          '</div>' +
          '<div class="a2MeterWrap"><div class="a2Fill ' + convColor + '" style="width:' + sess.conviction + '%"></div><div class="a2MeterMark"></div></div>' +
          '<div style="display:flex;gap:6px;flex-wrap:wrap;">' +
            '<span class="a2Pill">Live Shipped: ' + m.unitsShipped + 'u</span>' +
            '<span class="a2Pill">FPY: ' + m.fpyPct + '%</span>' +
            '<span class="a2Pill">Gross Margin: ' + m.grossMarginPct + '%</span>' +
            '<span class="a2Pill">Runway: ' + (m.runwayDays >= 999 ? "Stable" : (m.runwayDays + "d")) + '</span>' +
            '<span class="a2Pill">Readiness: ' + m.readinessScore + '/100</span>' +
          '</div>' +
          '<div class="a2Quote" style="font-size:13px;color:#eef2f6;background:#101822;">' +
            '<div class="a2Eyebrow" style="margin-bottom:4px;">' + esc(q.topic) + '</div>' +
            '&ldquo;' + esc(q.prompt) + '&rdquo;' +
          '</div>' +
          '<div style="display:flex;flex-direction:column;gap:7px;">' + choicesHtml + '</div>' +
          transcriptHtml +
        '</div>';
    } else if (sess.status === "term_sheet" && sess.termSheet) {
      const inv = ACT2.INVESTORS.find(function (x) { return x.id === sess.investorId; });
      const ts = sess.termSheet;
      if (!tsDraft || tsDraft.investorId !== inv.id) {
        tsDraft = {
          investorId: inv.id,
          checkSize: ts.checkSize,
          equityPct: ts.equityPct,
          aprPct: ts.aprPct,
          rebatePerUnit: ts.rebatePerUnit
        };
      }

      const pipsHtml = Array.from({ length: ts.maxPatience }, function (_, i) {
        return '<span class="a2Pip ' + (i < ts.patience ? "" : "spent") + '"></span>';
      }).join("");

      let termControls = "";
      if (inv.type === "debt") {
        termControls =
          '<div class="a2Grid2">' +
            '<div class="a2NegBox">' +
              '<div class="a2Row"><span style="font-size:12px;">Counter Loan Principal</span><strong style="font-family:var(--font-mono);color:#f7c774;">' + fmtMoney(tsDraft.checkSize) + '</strong></div>' +
              '<input class="a2Range" type="range" min="' + inv.minCheck + '" max="' + inv.maxCheck + '" step="5000" value="' + tsDraft.checkSize + '" data-a2ts="checkSize">' +
            '</div>' +
            '<div class="a2NegBox">' +
              '<div class="a2Row"><span style="font-size:12px;">Counter Interest Rate (APR)</span><strong style="font-family:var(--font-mono);color:#57bce8;">' + Number(tsDraft.aprPct).toFixed(1) + '% APR</strong></div>' +
              '<input class="a2Range" type="range" min="' + (inv.minAprPct - 1.0) + '" max="' + inv.maxAprPct + '" step="0.2" value="' + tsDraft.aprPct + '" data-a2ts="aprPct">' +
            '</div>' +
          '</div>';
      } else if (inv.type === "oem_advance") {
        termControls =
          '<div class="a2Grid2">' +
            '<div class="a2NegBox">' +
              '<div class="a2Row"><span style="font-size:12px;">Counter Advance Size</span><strong style="font-family:var(--font-mono);color:#f7c774;">' + fmtMoney(tsDraft.checkSize) + '</strong></div>' +
              '<input class="a2Range" type="range" min="' + inv.minCheck + '" max="' + inv.maxCheck + '" step="5000" value="' + tsDraft.checkSize + '" data-a2ts="checkSize">' +
            '</div>' +
            '<div class="a2NegBox">' +
              '<div class="a2Row"><span style="font-size:12px;">Counter Unit Rebate ($/u)</span><strong style="font-family:var(--font-mono);color:#57bce8;">$' + tsDraft.rebatePerUnit + ' / unit</strong></div>' +
              '<input class="a2Range" type="range" min="10" max="20" step="1" value="' + tsDraft.rebatePerUnit + '" data-a2ts="rebatePerUnit">' +
            '</div>' +
          '</div>';
      } else {
        const draftFounderAfter = Math.max(15, Number((state.act2.capTable.founderPct - tsDraft.equityPct).toFixed(1)));
        const draftPre = Math.round(((tsDraft.checkSize / (Math.max(1, tsDraft.equityPct) / 100)) - tsDraft.checkSize) / 10000) * 10000;
        termControls =
          '<div class="a2Grid2">' +
            '<div class="a2NegBox">' +
              '<div class="a2Row"><span style="font-size:12px;">Counter Check Size</span><strong style="font-family:var(--font-mono);color:#f7c774;">' + fmtMoney(tsDraft.checkSize) + '</strong></div>' +
              '<input class="a2Range" type="range" min="' + inv.minCheck + '" max="' + inv.maxCheck + '" step="5000" value="' + tsDraft.checkSize + '" data-a2ts="checkSize">' +
            '</div>' +
            '<div class="a2NegBox">' +
              '<div class="a2Row"><span style="font-size:12px;">Counter Equity % (Lower = Greedier)</span><strong style="font-family:var(--font-mono);color:#38c98a;">' + Number(tsDraft.equityPct).toFixed(1) + '% Eq (Founder: ' + draftFounderAfter + '%)</strong></div>' +
              '<input class="a2Range" type="range" min="' + Math.max(2, inv.minEquityPct - 4) + '" max="' + inv.maxEquityPct + '" step="0.5" value="' + tsDraft.equityPct + '" data-a2ts="equityPct">' +
              '<div style="font-size:11px;color:#9fb0c2;">Implied Pre-Money Cap: ' + fmtMoney(draftPre) + '</div>' +
            '</div>' +
          '</div>';
      }

      stageHtml =
        '<div class="a2Card green" style="margin-top:12px;">' +
          '<div class="a2Row">' +
            '<div>' +
              '<div class="a2Eyebrow" style="color:#38c98a;">LIVE TERM SHEET ISSUED | CONVICTION ' + sess.conviction + '/100</div>' +
              '<div style="font-size:16px;font-weight:700;color:#eef2f6;">' + esc(inv.name) + ' | ' + esc(ts.instrument) + '</div>' +
            '</div>' +
            '<div style="display:flex;gap:8px;align-items:center;">' +
              '<span style="font:600 10px/1 var(--font-mono);color:#9fb0c2;">INVESTOR PATIENCE</span>' +
              '<div class="a2PipRow">' + pipsHtml + '</div>' +
            '</div>' +
          '</div>' +
          '<div class="a2Grid4">' +
            '<div class="a2Kpi green"><span>Wire Amount</span><b>' + fmtMoney(ts.checkSize) + '</b><small>' + esc(ts.tranches) + '</small></div>' +
            (inv.type === "debt"
              ? '<div class="a2Kpi cyan"><span>Interest / Equity</span><b>' + ts.aprPct + '% APR</b><small>0% Equity Dilution | $' + ts.dailyPayment + '/d</small></div>'
              : inv.type === "oem_advance"
                ? '<div class="a2Kpi cyan"><span>Repayment Rebate</span><b>$' + ts.rebatePerUnit + '/unit</b><small>0% Equity | ' + ts.rebateUnits.toLocaleString() + ' units</small></div>'
                : '<div class="a2Kpi amber"><span>Equity / Dilution</span><b>' + ts.equityPct + '%</b><small>Pre-Money Cap: ' + fmtMoney(ts.valuationCap) + '</small></div>') +
            '<div class="a2Kpi"><span>Founder After Close</span><b>' + Math.max(15, Number((state.act2.capTable.founderPct - ts.equityPct).toFixed(1))) + '%</b><small>Current: ' + state.act2.capTable.founderPct.toFixed(1) + '%</small></div>' +
            '<div class="a2Kpi green"><span>Act 3 Unlock</span><b>Factory Lease</b><small>Unlocks 2,500 sq ft Bay</small></div>' +
          '</div>' +
          termControls +
          '<div class="a2Quote">' + esc(ts.negotiationNotes[0] || "") + '</div>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;">' +
            '<button class="btnGhost" data-a2act="counter_ts" type="button" style="min-height:40px;">Submit Counter-Offer (Walk-Away Risk if Greedy)</button>' +
            '<button class="btnPrimary btnEmerald" data-a2act="close_round" type="button" style="flex:1;min-height:40px;">Sign Term Sheet &amp; Wire ' + fmtMoney(ts.checkSize) + '</button>' +
          '</div>' +
        '</div>';
    } else if (sess.status === "closed") {
      stageHtml =
        '<div class="a2Card green" style="margin-top:12px;">' +
          '<div class="a2Eyebrow" style="color:#38c98a;">WIRE CONFIRMED | ROUND CLOSED</div>' +
          '<div style="font-size:16px;font-weight:700;color:#eef2f6;">Funds from ' + esc(sess.investorName) + ' hit your business bank account!</div>' +
          '<div style="font-size:12px;color:#d6eee2;">Bank Cash: ' + fmtMoney(state.cash) + ' | Founder Ownership: ' + state.act2.capTable.founderPct.toFixed(1) + '% | Act 3 Industrial Factory Lease is now unlocked.</div>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;">' +
            (!state.act2.act3FactoryLeaseSigned
              ? '<button class="btnPrimary btnEmerald" data-a2act="sign_act3_lease" type="button" style="min-height:38px;">Sign Act 3 Industrial Factory Lease ($12,000)</button>'
              : '<button class="btnPrimary btnEmerald" data-a2act="enter_factory_floor" type="button" style="min-height:38px;">Enter Act 3+ Factory Floor</button>') +
            '<button class="btnGhost" data-a2act="go_deck" type="button" style="min-height:38px;">View Updated Cap Table</button>' +
            '<button class="btnGhost" data-a2act="abandon_pitch" type="button" style="min-height:38px;">Pitch Another Investor</button>' +
          '</div>' +
        '</div>';
    } else {
      stageHtml =
        '<div class="a2Card amber" style="margin-top:12px;">' +
          '<div class="a2Row">' +
            '<strong style="font-size:14px;color:#f28b82;">' + esc(sess.investorName) + ' ' + (sess.status === "walked" ? "Walked Away from the Term Sheet" : "Passed After Pitch Grilling") + '</strong>' +
            '<span class="a2Pill danger">Final Conviction: ' + sess.conviction + '/100</span>' +
          '</div>' +
          '<div class="a2Quote">' +
            (sess.termSheet && sess.termSheet.negotiationNotes.length
              ? esc(sess.termSheet.negotiationNotes[0])
              : "Ship more validated ThermoLock-82 units, lift FPY above 95%, and avoid bluffing during due diligence.") +
          '</div>' +
          '<button class="btnGhost" data-a2act="abandon_pitch" type="button" style="min-height:36px;align-self:flex-start;">Return to Funding Sources</button>' +
        '</div>';
    }

    const boardroomBanner =
      '<div class="a2Card amber" style="margin-bottom:12px;">' +
        '<div class="a2Row" style="flex-wrap:wrap;gap:10px;">' +
          '<div>' +
            '<div class="a2Eyebrow">18th-Floor Downtown Detroit Glass Boardroom</div>' +
            '<div style="font-size:14px;font-weight:700;color:#eef2f6;margin-top:2px;">Step inside the 3D Investor Pitch Boardroom with your live deck &amp; machined ThermoLock-82 prototype.</div>' +
          '</div>' +
          '<button class="btnPrimary" data-a2act="enter_pitch_room" type="button" style="min-height:38px;padding:0 16px;font-size:12.5px;">Enter 3D Boardroom Pitch</button>' +
        '</div>' +
      '</div>';

    return boardroomBanner + '<div class="' + (compact ? "a2Grid5" : "a2Grid3") + '">' + investorCards + '</div>' + stageHtml;
  }

  function render() {
    const modal = document.getElementById("act2Modal");
    if (!modal || modal.classList.contains("hidden")) return;
    const state = getState();
    if (!state) return;

    document.getElementById("a2CashBadge").textContent = "Cash: " + fmtMoney(state.cash);
    document.getElementById("a2CrewBadge").textContent = "Crew: " + state.act2.crew.length + "/" + ACT2.MAX_GARAGE_STATIONS;
    document.getElementById("a2OwnerBadge").textContent = "Founder: " + state.act2.capTable.founderPct.toFixed(1) + "%";

    modal.querySelectorAll(".a2Tab[data-a2tab]").forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-a2tab") === activeTab);
    });

    const body = document.getElementById("a2Body");
    let html = renderNoticeHtml();
    if (activeTab === "lot") html += renderLotTab(state);
    else if (activeTab === "floor") html += renderFloorTab(state);
    else if (activeTab === "deck") html += renderDeckTab(state);
    else if (activeTab === "pitch") html += renderPitchTab(state);

    body.innerHTML = html;
    wireEvents(body, state);
  }

  function wireEvents(body, state) {
    // Wage sliders
    body.querySelectorAll("input[data-a2wage]").forEach(function (inp) {
      inp.addEventListener("input", function () {
        const id = inp.getAttribute("data-a2wage");
        const val = parseInt(inp.value, 10);
        wageDrafts[id] = val;
        const ro = document.getElementById("wageReadout_" + id);
        if (ro) ro.textContent = "$" + val + "/hr ($" + (val * ACT2.SHIFT_HOURS) + "/shift)";
        const btn = body.querySelector('button[data-a2act="negotiate_hire"][data-id="' + id + '"]');
        if (btn && !btn.disabled) btn.textContent = "Offer $" + val + "/hr & Hire for Shift";
      });
    });

    // Station reassignment selects
    body.querySelectorAll("select[data-a2assign]").forEach(function (sel) {
      sel.addEventListener("change", function () {
        const workerId = sel.getAttribute("data-a2assign");
        const res = ACT2.assignStation(state, workerId, sel.value);
        if (res.ok) {
          noticeMsg = { text: "Reassigned " + res.worker.name + " to " + sel.options[sel.selectedIndex].text + ".", tone: "good" };
          commitState(res.state, "sfx_metal_pick");
        }
      });
    });

    // Term sheet sliders
    body.querySelectorAll("input[data-a2ts]").forEach(function (inp) {
      inp.addEventListener("input", function () {
        const field = inp.getAttribute("data-a2ts");
        if (!tsDraft) tsDraft = {};
        tsDraft[field] = Number(inp.value);
        render();
      });
    });

    // Click actions
    body.querySelectorAll("[data-a2act]").forEach(function (el) {
      el.addEventListener("click", function () {
        const act = el.getAttribute("data-a2act");
        if (act === "clear_notice") { noticeMsg = null; render(); return; }
        if (act === "go_floor") { activeTab = "floor"; noticeMsg = null; render(); return; }
        if (act === "go_lot") { activeTab = "lot"; noticeMsg = null; render(); return; }
        if (act === "go_deck") { activeTab = "deck"; noticeMsg = null; render(); return; }
        if (act === "go_pitch") { activeTab = "pitch"; noticeMsg = null; render(); return; }

        if (act === "set_wage") {
          wageDrafts[el.getAttribute("data-id")] = parseInt(el.getAttribute("data-val"), 10);
          render();
          return;
        }
        if (act === "refresh_lot") {
          const res = ACT2.refreshDepotPool(state);
          wageDrafts = {};
          noticeMsg = { text: "Refreshed 6:30 AM Home Depot lot with today's day-laborers.", tone: "" };
          commitState(res.state, "sfx_metal_pick");
          return;
        }
        if (act === "negotiate_hire") {
          const id = el.getAttribute("data-id");
          const cand = state.act2.dailyPool.find(function (p) { return p.id === id; });
          const offer = typeof wageDrafts[id] === "number" ? wageDrafts[id] : (cand ? (cand.counterRate || cand.askRate) : 22);
          const res = ACT2.negotiateWorker(state, id, offer);
          if (!res.ok) {
            noticeMsg = { text: res.reason, tone: "danger" };
            render();
          } else if (res.outcome === "hired") {
            noticeMsg = { text: res.worker.name + " hired at $" + res.worker.agreedRate + "/hr (" + res.tier + ")! '" + res.quote + "'", tone: "good" };
            commitState(res.state, "sfx_order_chime");
          } else if (res.outcome === "counter") {
            wageDrafts[id] = res.counterRate;
            noticeMsg = { text: res.worker.name + " countered at $" + res.counterRate + "/hr: '" + res.quote + "'", tone: "" };
            commitState(res.state, "sfx_ratchet");
          } else {
            noticeMsg = { text: res.worker.name + " walked off! '" + res.quote + "'", tone: "danger" };
            commitState(res.state, "sfx_phone_hangup");
          }
          return;
        }
        if (act === "dismiss_worker") {
          const res = ACT2.dismissWorker(state, el.getAttribute("data-id"));
          if (res.ok) {
            noticeMsg = { text: "Released " + res.dismissed.name + " from the garage crew.", tone: "" };
            commitState(res.state, "sfx_metal_pick");
          }
          return;
        }
        if (act === "convert_w2") {
          const res = ACT2.convertToW2(state, el.getAttribute("data-id"));
          if (res.ok) {
            noticeMsg = { text: res.worker.name + " is now W-2 Full-Time (99% reliability)!", tone: "good" };
            commitState(res.state, "sfx_order_chime");
          } else {
            noticeMsg = { text: res.reason, tone: "danger" };
            render();
          }
          return;
        }
        if (act === "buy_kits") {
          const qty = parseInt(el.getAttribute("data-qty"), 10);
          const res = SIM.orderKits(state, qty);
          if (res.ok) {
            noticeMsg = { text: "Ordered " + qty + " raw 20-part kits @ $" + res.unitCost + "/kit ($" + res.totalCost + ").", tone: "good" };
            commitState(res.state, "sfx_metal_fit");
          } else {
            noticeMsg = { text: res.reason, tone: "danger" };
            render();
          }
          return;
        }
        if (act === "ship_ready") {
          const res = SIM.shipFinishedBatch(state);
          if (res.ok) {
            noticeMsg = { text: "Shipped " + res.shipped + " finished ThermoLock-82 units! Issued invoice for $" + res.invoiceAmount.toLocaleString() + ".", tone: "good" };
            commitState(res.state, "sfx_order_chime");
          } else {
            noticeMsg = { text: res.reason, tone: "danger" };
            render();
          }
          return;
        }
        if (act === "run_shift") {
          const res = ACT2.runCrewShift(state);
          if (res.ok) {
            const r = res.report;
            noticeMsg = {
              text: "Garage Shift #" + r.shiftNum + " complete: +" + r.unitsBuilt + " valves built (" + r.scrapUnits + " scrap, FPY " + r.fpyPct + "%), $" + r.wagesPaid + " wages paid.",
              tone: r.unitsBuilt > 0 ? "good" : "danger"
            };
            commitState(res.state, "sfx_order_chime");
          } else {
            noticeMsg = { text: res.reason, tone: "danger" };
            render();
          }
          return;
        }
        if (act === "start_pitch") {
          tsDraft = null;
          const res = ACT2.startPitch(state, el.getAttribute("data-id"));
          if (res.ok) {
            noticeMsg = { text: res.session.openingNote, tone: "" };
            commitState(res.state, "sfx_metal_pick");
          } else {
            noticeMsg = { text: res.reason, tone: "danger" };
            render();
          }
          return;
        }
        if (act === "answer_q") {
          const idx = parseInt(el.getAttribute("data-idx"), 10);
          const res = ACT2.answerQuestion(state, idx);
          if (res.ok) {
            const e = res.lastEntry;
            noticeMsg = {
              text: e.verdictTag + " (" + (e.delta >= 0 ? "+" : "") + e.delta + " Conviction): " + e.reply,
              tone: e.delta > 0 ? "good" : "danger"
            };
            tsDraft = null;
            commitState(res.state, e.delta > 0 ? "sfx_order_chime" : "sfx_ratchet");
          }
          return;
        }
        if (act === "counter_ts") {
          const res = ACT2.negotiateTermSheet(state, tsDraft || {});
          if (res.ok) {
            const note = res.session.termSheet ? res.session.termSheet.negotiationNotes[0] : "";
            noticeMsg = { text: note, tone: res.outcome === "walked" ? "danger" : res.outcome === "accepted" ? "good" : "" };
            tsDraft = null;
            commitState(res.state, res.outcome === "accepted" ? "sfx_metal_fit" : "sfx_ratchet");
          }
          return;
        }
        if (act === "close_round") {
          const res = ACT2.closeRound(state);
          if (res.ok) {
            noticeMsg = {
              text: "WIRED " + fmtMoney(res.closedRound.checkSize) + " from " + res.closedRound.name + "! Act 3 Industrial Factory Lease unlocked.",
              tone: "good"
            };
            tsDraft = null;
            commitState(res.state, "sfx_eureka");
          } else {
            noticeMsg = { text: res.reason, tone: "danger" };
            render();
          }
          return;
        }
        if (act === "abandon_pitch") {
          const res = ACT2.abandonPitch(state);
          tsDraft = null;
          noticeMsg = null;
          commitState(res.state, "sfx_metal_pick");
          return;
        }
        if (act === "sign_act3_lease") {
          const res = ACT2.unlockAct3FactoryLease(state);
          if (res.ok) {
            noticeMsg = { text: "Act 3 Industrial Factory Lease signed! Expanded to Stage 2 (2,500 sq ft Flex Bay).", tone: "good" };
            commitState(res.state, "sfx_eureka");
          } else {
            noticeMsg = { text: res.reason, tone: "danger" };
            render();
          }
          return;
        }
        if (act === "enter_depot_lot") {
          toggleModal(false);
          if (bridge && bridge.enterDepotLot) bridge.enterDepotLot();
          return;
        }
        if (act === "enter_pitch_room") {
          toggleModal(false);
          if (bridge && bridge.enterPitchRoom) bridge.enterPitchRoom(el.getAttribute("data-id") || null);
          return;
        }
        if (act === "enter_factory_floor") {
          toggleModal(false);
          if (bridge && bridge.enterFactoryFloor) bridge.enterFactoryFloor();
          return;
        }
      });
    });
  }

  function onPilotPOAccepted() {
    if (actsLocked()) return;
    ensureModalDOM();
    const banner = document.getElementById("act2PilotBanner");
    if (banner) banner.classList.remove("hidden");
    const s = bridge ? bridge.getState() : null;
    updateNavHighlight(s);
  }

  function init(hostBridge) {
    bridge = hostBridge;
    ensureModalDOM();

    const navBtn = document.getElementById("navAct2");
    if (navBtn && !navBtn.dataset.a2Bound) {
      navBtn.dataset.a2Bound = "1";
      navBtn.addEventListener("click", function () {
        toggleModal();
      });
    }

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        const modal = document.getElementById("act2Modal");
        if (modal && !modal.classList.contains("hidden")) {
          toggleModal(false);
        }
      }
    });

    if (bridge && bridge.getState) {
      const s = bridge.getState();
      syncGarageCrew3D(s);
      updateNavHighlight(s);
    }
  }

  function isOpen() {
    const m = document.getElementById("act2Modal");
    return !!(m && !m.classList.contains("hidden"));
  }

  function onCrewGlbReady() {
    last3DSignature = "";
    if (bridge && bridge.getState) {
      syncGarageCrew3D(bridge.getState());
    }
  }

  root.EPIPHANY_ACT2_UI = {
    init: init,
    open: function (tab) { toggleModal(true, tab || "lot"); },
    close: function () { toggleModal(false); },
    toggle: toggleModal,
    isOpen: isOpen,
    render: render,
    syncGarageCrew3D: syncGarageCrew3D,
    onCrewGlbReady: onCrewGlbReady,
    tick3D: tick3D,
    onPilotPOAccepted: onPilotPOAccepted,
    getWorkerArchetypeInfo: getWorkerArchetypeInfo
  };
})(typeof window !== "undefined" ? window : globalThis);
