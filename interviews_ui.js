/* Epiphany: character interview UI. Question list, subtitle line, notes panel, clip player and speech motion.
 * Logic lives in interviews.js; this file only renders it. See INTERVIEWS.md.
 */
(function (root) {
  "use strict";

  const IV = root.EPIPHANY_INTERVIEWS;
  const STATION_NAMES = {
    prep_deburr: "Prep and deburr",
    manual_assembly: "Manual assembly",
    leak_dyno_qc: "Leak and dyno check",
    pack_ship: "Pack and ship"
  };

  // 20 px stroke icons. Each carries meaning: a topic, a follow-up, an asked question, or the notes.
  const ICONS = {
    briefcase: '<rect x="3" y="7" width="14" height="9" rx="1.5"/><path d="M7.5 7V5.2A1.2 1.2 0 0 1 8.7 4h2.6a1.2 1.2 0 0 1 1.2 1.2V7M3 11.2h14"/>',
    wrench: '<path d="M12.6 3.2a3.8 3.8 0 0 0-3.4 5.3L3.6 14a1.6 1.6 0 0 0 2.3 2.3l5.6-5.6a3.8 3.8 0 0 0 5.2-3.5l-2.3 1.4-2-1.2V5l1.9-1.3a3.8 3.8 0 0 0-1.7-.5z"/>',
    gauge: '<path d="M3.5 14.5a7 7 0 1 1 13 0"/><path d="M10 12.5l3.2-4.2"/><circle cx="10" cy="12.8" r="1.1"/>',
    clock: '<circle cx="10" cy="10" r="6.8"/><path d="M10 6.2V10l2.6 1.7"/>',
    dollar: '<path d="M10 3v14M13.2 6.4c-.5-1-1.7-1.6-3.2-1.6-1.9 0-3.2.9-3.2 2.4 0 3.4 6.6 1.6 6.6 5.2 0 1.5-1.4 2.5-3.4 2.5-1.7 0-3-.7-3.5-1.9"/>',
    person: '<circle cx="10" cy="6.6" r="3"/><path d="M4 16.5c.6-3 2.9-4.6 6-4.6s5.4 1.6 6 4.6"/>',
    notes: '<path d="M5 3.5h7.5L15.5 6.5v10H5z"/><path d="M12.5 3.5v3h3M7.5 9.5h5.5M7.5 12.5h5.5"/>',
    check: '<path d="M4.5 10.5l3.5 3.5 7.5-8"/>',
    follow: '<path d="M5 4v6.5h9.5M11.5 7.5l3 3-3 3"/>'
  };

  function icon(name) {
    return '<svg class="ivIcon" viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (ICONS[name] || "") + "</svg>";
  }

  function esc(str) {
    return String(str == null ? "" : str).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  const CSS = [
    "#ivRoot { position: fixed; inset: 0; z-index: 40; pointer-events: none; font-family: var(--font-ui, 'Inter', system-ui, sans-serif); color: #eef2f6; }",
    "#ivRoot .ivIcon { display: block; flex: none; }",
    "#ivDock { position: fixed; left: 24px; right: 480px; bottom: 18px; display: flex; flex-direction: column; align-items: center; gap: 8px; pointer-events: none; }",
    "#ivRoot.notesOpen #ivDock { left: 370px; }",
    "#ivSub { pointer-events: auto; cursor: pointer; max-width: min(720px, 100%); padding: 9px 14px; border-radius: 10px; background: rgba(8, 12, 17, 0.86); backdrop-filter: blur(8px); font-size: 16px; line-height: 1.42; color: #f3f6fa; text-align: center; text-wrap: pretty; }",
    "#ivSub b { display: block; margin-bottom: 2px; font: 700 11px/1.2 var(--font-mono, monospace); letter-spacing: 0.08em; text-transform: uppercase; color: #f7c774; }",
    "#ivMini { pointer-events: auto; display: flex; gap: 6px; padding: 6px; border-radius: 12px; background: rgba(12, 18, 25, 0.94); border: 1px solid rgba(186, 204, 224, 0.20); }",
    "#ivPanel { position: fixed; right: 18px; bottom: 18px; width: 440px; }",
    "body.ivOpen #dlHintBar { display: none; }",
    "#ivPanel, #ivNotes { pointer-events: auto; }",
    "#ivPanel { border-radius: 14px; background: rgba(12, 18, 25, 0.94); border: 1px solid rgba(186, 204, 224, 0.20); box-shadow: 0 20px 50px rgba(0, 0, 0, 0.62); backdrop-filter: blur(12px); overflow: hidden; }",
    "#ivHead { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 9px 12px 0 14px; }",
    "#ivHead strong { font-size: 15px; font-weight: 700; color: #f2f5f9; }",
    "#ivHead span { font: 600 12px/1 var(--font-mono, monospace); color: #9fb0c2; }",
    "#ivHead span b { color: #f7c774; font-weight: 700; }",
    "#ivNotice { margin: 8px 14px 0; font-size: 13px; line-height: 1.35; color: #f0b9a8; }",
    "#ivTopics { display: flex; gap: 4px; padding: 8px 10px 6px; }",
    ".ivTopic { position: relative; display: inline-flex; align-items: center; justify-content: center; gap: 7px; min-width: 44px; height: 40px; padding: 0 10px; border: 0; border-radius: 9px; background: transparent; color: #9fb0c2; font: 600 13px/1 var(--font-ui, sans-serif); cursor: pointer; }",
    ".ivTopic:hover { color: #eef2f6; background: rgba(186, 204, 224, 0.08); }",
    ".ivTopic.on { background: #26313f; color: #f7e6c4; font-weight: 700; }",
    ".ivTopic .ivTopicLabel { display: none; white-space: nowrap; }",
    ".ivTopic.on .ivTopicLabel { display: inline; }",
    ".ivTopic .ivDot { position: absolute; top: 7px; right: 7px; width: 6px; height: 6px; border-radius: 50%; background: #f7c774; }",
    ".ivTopic.on .ivDot { display: none; }",
    "#ivList { display: flex; flex-direction: column; padding: 0 6px 6px; }",
    ".ivQ { display: flex; align-items: center; gap: 10px; min-height: 44px; padding: 6px 10px; border: 0; border-radius: 9px; background: transparent; color: #eef2f6; text-align: left; font: 500 15px/1.25 var(--font-ui, sans-serif); cursor: pointer; }",
    ".ivQ:hover, .ivQ:focus-visible { background: rgba(186, 204, 224, 0.09); outline: none; }",
    ".ivQ kbd { flex: none; width: 22px; height: 22px; border-radius: 6px; background: #1b2531; border: 1px solid rgba(186, 204, 224, 0.22); font: 700 11px/20px var(--font-mono, monospace); color: #c2cedb; text-align: center; }",
    ".ivQ .ivQText { flex: 1; min-width: 0; }",
    ".ivQ .ivQCost { flex: none; font: 600 11px/1 var(--font-mono, monospace); color: #8b9aad; }",
    ".ivQ.asked { color: #7f8ea0; }",
    ".ivQ.asked .ivIcon { color: #6f8094; }",
    ".ivQ.follow .ivQText { font-weight: 700; color: #f7e6c4; }",
    ".ivQ.follow .ivIcon { color: #f7c774; }",
    ".ivEmpty { padding: 12px 12px 14px; font-size: 14px; color: #9fb0c2; }",
    "#ivFoot { display: flex; gap: 6px; padding: 8px 10px 10px; border-top: 1px solid rgba(186, 204, 224, 0.12); }",
    ".ivBtn { display: inline-flex; align-items: center; justify-content: center; gap: 7px; min-height: 40px; padding: 0 13px; border-radius: 9px; border: 1px solid rgba(186, 204, 224, 0.24); background: #151e29; color: #eef2f6; font: 600 13px/1 var(--font-ui, sans-serif); cursor: pointer; }",
    ".ivBtn:hover { border-color: rgba(247, 199, 116, 0.70); }",
    ".ivBtn.primary { flex: 1; background: linear-gradient(180deg, #e6a23c, #c47e1d); border-color: #f7c774; color: #11151b; font-weight: 700; }",
    ".ivBtn small { font: 700 11px/1 var(--font-mono, monospace); color: #9fb0c2; }",
    ".ivBtn.primary small { color: #3a2a10; }",
    "#ivTip { position: fixed; z-index: 42; max-width: 300px; padding: 8px 10px; border-radius: 8px; background: #05080c; border: 1px solid rgba(186, 204, 224, 0.26); box-shadow: 0 10px 26px rgba(0, 0, 0, 0.6); font-size: 13px; line-height: 1.4; color: #d6e0ec; pointer-events: none; }",
    "#ivNotes { position: fixed; top: 64px; left: 14px; bottom: 14px; width: 340px; display: flex; flex-direction: column; border-radius: 14px; background: rgba(12, 18, 25, 0.95); border: 1px solid rgba(186, 204, 224, 0.20); box-shadow: 0 20px 50px rgba(0, 0, 0, 0.62); backdrop-filter: blur(12px); }",
    "#ivNotesHead { display: flex; align-items: center; justify-content: space-between; padding: 12px 12px 8px 16px; }",
    "#ivNotesHead strong { font-size: 15px; font-weight: 700; }",
    "#ivNotesBody { flex: 1; overflow-y: auto; padding: 0 16px 16px; scrollbar-width: thin; scrollbar-color: rgba(230, 162, 60, 0.62) rgba(10, 14, 19, 0.92); }",
    "#ivNotesBody::-webkit-scrollbar { width: 8px; }",
    "#ivNotesBody::-webkit-scrollbar-track { background: rgba(10, 14, 19, 0.92); border-radius: 99px; }",
    "#ivNotesBody::-webkit-scrollbar-thumb { background: linear-gradient(180deg, rgba(230,162,60,0.72), rgba(168,112,34,0.72)); border-radius: 99px; }",
    "#ivNotesBody h4 { margin: 16px 0 6px; font: 700 11px/1.2 var(--font-mono, monospace); letter-spacing: 0.08em; text-transform: uppercase; color: #9fb0c2; }",
    "#ivNotesBody h4:first-child { margin-top: 4px; }",
    "#ivNotesBody p { margin: 0 0 8px; font-size: 14px; line-height: 1.42; color: #dbe4ee; }",
    "#ivNotesBody p.struck { color: #8b9aad; }",
    "#ivNotesBody p.struck em { display: block; font-style: normal; font-weight: 700; color: #f0b9a8; }",
    "#ivNotesBody p.none { color: #7f8ea0; }",
    ".ivKnow { display: grid; grid-template-columns: 1fr auto; gap: 5px 12px; font-size: 14px; }",
    ".ivKnow dt { color: #9fb0c2; } .ivKnow dd { margin: 0; text-align: right; font-weight: 700; color: #eef2f6; }",
    ".ivKnow dd.unknown { font-weight: 500; color: #7f8ea0; } .ivKnow dd.claim { font-weight: 500; color: #d6e0ec; }",
    "#ivRoot .hidden { display: none !important; }",
    "@media (max-height: 520px) {",
    "  #ivPanel { width: 340px; right: 10px; bottom: 10px; }",
    "  #ivDock { right: 362px; left: 12px; bottom: 10px; }",
    "  .ivQ { min-height: 34px; padding: 3px 10px; font-size: 14px; }",
    "  #ivTopics { padding: 4px 10px 2px; } .ivTopic { height: 34px; }",
    "  #ivFoot { padding: 5px 10px 6px; } .ivBtn { min-height: 34px; }",
    "  #ivSub { font-size: 14px; }",
    "}",
    "@media (max-width: 700px) and (min-height: 521px) {",
    "  #ivDock, #ivRoot.notesOpen #ivDock { left: 10px; right: 10px; bottom: 10px; align-items: stretch; }",
    "  #ivPanel { position: static; width: auto; }",
    "  #ivSub { align-self: center; font-size: 15px; padding: 7px 11px; }",
    "  #ivRoot.speaking #ivTopics, #ivRoot.speaking #ivList, #ivRoot.speaking #ivNotice { display: none; }",
    "  #ivNotes { top: 10px; left: 10px; right: 10px; bottom: 10px; width: auto; z-index: 1; }",
    "}"
  ].join("\n");

  let cfg = { clips: null, isMuted: function () { return false; }, playSfx: function () {}, getState: null, setState: null };
  let session = null; // { characterId, topicId, mode: "questions" | "offer", onOffer, onClose, onChange }
  let rootEl = null;
  let styleEl = null;
  let notesOpen = false;
  let keyHandler = null;

  // Speech state shared with driveSpeech. amp is 0 to 1.
  const speech = { active: false, amp: 0, t: 0, until: 0, timer: null, token: 0, line: null };
  let audioEl = null;
  let audioCtx = null;
  let analyser = null;
  let analyserBuf = null;

  function configure(options) {
    Object.keys(options || {}).forEach(function (k) { cfg[k] = options[k]; });
  }

  function hasClip(path) {
    const c = cfg.clips;
    if (!c) return false;
    return typeof c.has === "function" ? c.has(path) : c.indexOf(path) !== -1;
  }

  function state() {
    return cfg.getState ? cfg.getState() : null;
  }

  function ensureDom() {
    if (rootEl) return;
    styleEl = document.createElement("style");
    styleEl.id = "ivStyles";
    styleEl.textContent = CSS;
    document.head.appendChild(styleEl);
    rootEl = document.createElement("div");
    rootEl.id = "ivRoot";
    rootEl.innerHTML =
      '<div id="ivDock">' +
        '<div id="ivSub" class="hidden" role="status" aria-live="polite"></div>' +
        '<div id="ivMini" class="hidden"></div>' +
        '<div id="ivPanel" class="hidden"></div>' +
      "</div>" +
      '<aside id="ivNotes" class="hidden" aria-label="Interview notes"></aside>' +
      '<div id="ivTip" class="hidden" role="tooltip"></div>';
    document.body.appendChild(rootEl);
    // Clicking the subtitle skips the rest of the line.
    q("#ivSub").addEventListener("click", stopSpeech);
  }

  function q(sel) {
    return rootEl ? rootEl.querySelector(sel) : null;
  }

  // ---------- View model (also the contract for another renderer) ----------

  function getViewModel() {
    if (!session) return null;
    const s = state();
    const data = IV.getCharacter(session.characterId);
    if (!s || !data) return { characterId: session.characterId, loading: true };
    const topics = IV.getTopics(s, session.characterId);
    const questions = IV.getQuestions(s, session.characterId, session.topicId);
    const cand = ((s.act2 && s.act2.dailyPool) || []).find(function (c) { return c.id === session.characterId; });
    return {
      canAsk: !cand || cand.status === "available" || cand.status === "countered",
      characterId: session.characterId,
      name: data.name,
      mode: session.mode,
      clock: IV.getLotClock(s).label,
      topics: topics,
      topicId: session.topicId,
      questions: questions,
      notes: IV.getNotes(s, session.characterId),
      known: IV.getKnownStats(s, session.characterId),
      subtitle: speech.line
    };
  }

  // ---------- Rendering ----------

  function render() {
    if (!rootEl) return;
    const panel = q("#ivPanel");
    const mini = q("#ivMini");
    const vm = getViewModel();
    rootEl.classList.toggle("notesOpen", !!(vm && notesOpen));
    document.body.classList.toggle("ivOpen", !!vm);
    mini.classList.add("hidden");
    if (!vm) {
      panel.classList.add("hidden");
      renderNotes(null);
      return;
    }
    panel.classList.remove("hidden");
    if (vm.loading) {
      panel.innerHTML = '<div class="ivEmpty">One moment.</div>';
      return;
    }
    if (vm.mode === "offer") {
      panel.classList.add("hidden");
      mini.classList.remove("hidden");
      mini.innerHTML =
        (vm.canAsk ? '<button class="ivBtn" data-iv="questions" type="button">Back to questions</button>' : "") +
        '<button class="ivBtn" data-iv="notes" type="button">' + icon("notes") + "Notes <small>" + vm.notes.count + "</small></button>";
      wirePanel(mini, vm);
      renderNotes(vm);
      return;
    }

    let rows = "";
    for (let i = 0; i < vm.questions.length; i++) {
      const item = vm.questions[i];
      const lead = item.asked ? icon("check") : (item.followUp ? icon("follow") : "");
      rows +=
        '<button class="ivQ' + (item.asked ? " asked" : "") + (item.followUp && !item.asked ? " follow" : "") + '" type="button" data-q="' + esc(item.id) + '" data-tip="' + esc(item.detail) + '">' +
          "<kbd>" + (i + 1) + "</kbd>" + lead +
          '<span class="ivQText">' + esc(item.ask) + "</span>" +
          '<span class="ivQCost">' + (item.asked ? "asked" : item.minutes + " min") + "</span>" +
        "</button>";
    }
    if (!rows) rows = '<div class="ivEmpty">Nothing more to ask here.</div>';

    panel.innerHTML =
      '<div id="ivHead"><strong>' + esc(vm.name) + "</strong><span>It is <b>" + esc(vm.clock) + "</b></span></div>" +
      (session.notice ? '<div id="ivNotice">' + esc(session.notice) + "</div>" : "") +
      '<div id="ivTopics" role="tablist">' +
        vm.topics.map(function (t) {
          const on = t.id === vm.topicId;
          return '<button class="ivTopic' + (on ? " on" : "") + '" type="button" role="tab" aria-selected="' + on + '" data-topic="' + esc(t.id) + '" data-tip="' + esc(t.label + (t.unasked ? ": " + t.unasked + " not asked" : ": all asked")) + '" aria-label="' + esc(t.label) + '">' +
            icon(t.icon) + '<span class="ivTopicLabel">' + esc(t.label) + "</span>" + (t.unasked ? '<span class="ivDot"></span>' : "") +
          "</button>";
        }).join("") +
      "</div>" +
      '<div id="ivList">' + rows + "</div>" +
      '<div id="ivFoot">' +
        '<button class="ivBtn primary" data-iv="offer" type="button">Make an offer</button>' +
        '<button class="ivBtn" data-iv="notes" type="button" data-tip="What you have learned about ' + esc(vm.name) + '">' + icon("notes") + "Notes <small>" + vm.notes.count + "</small></button>" +
        '<button class="ivBtn" data-iv="end" type="button">End <small>Esc</small></button>' +
      "</div>";
    wirePanel(panel, vm);
    renderNotes(vm);
  }

  function wirePanel(panel, vm) {
    panel.querySelectorAll("[data-q]").forEach(function (b) {
      b.addEventListener("click", function () { askQuestion(b.getAttribute("data-q")); });
    });
    panel.querySelectorAll("[data-topic]").forEach(function (b) {
      b.addEventListener("click", function () { setTopic(b.getAttribute("data-topic")); });
    });
    panel.querySelectorAll("[data-iv]").forEach(function (b) {
      const act = b.getAttribute("data-iv");
      b.addEventListener("click", function () {
        if (act === "offer") enterOffer();
        else if (act === "questions") { session.mode = "questions"; if (session.onQuestions) session.onQuestions(); render(); }
        else if (act === "notes") toggleNotes();
        else if (act === "end") end();
      });
    });
    panel.querySelectorAll("[data-tip]").forEach(function (b) {
      b.addEventListener("pointerenter", function () { showTip(b); });
      b.addEventListener("focus", function () { showTip(b); });
      b.addEventListener("pointerleave", hideTip);
      b.addEventListener("blur", hideTip);
    });
  }

  function showTip(el) {
    const tip = q("#ivTip");
    if (!tip) return;
    tip.textContent = el.getAttribute("data-tip") || "";
    tip.classList.remove("hidden");
    const r = el.getBoundingClientRect();
    const tr = tip.getBoundingClientRect();
    const panelRect = q("#ivPanel").getBoundingClientRect();
    if (panelRect.left - tr.width - 12 >= 8) {
      tip.style.left = (panelRect.left - tr.width - 10) + "px";
      tip.style.top = Math.max(8, Math.min(window.innerHeight - tr.height - 8, r.top + r.height * 0.5 - tr.height * 0.5)) + "px";
    } else {
      tip.style.left = Math.max(8, Math.min(window.innerWidth - tr.width - 8, r.left + r.width * 0.5 - tr.width * 0.5)) + "px";
      tip.style.top = Math.max(8, r.top - tr.height - 8) + "px";
    }
  }

  function hideTip() {
    const tip = q("#ivTip");
    if (tip) tip.classList.add("hidden");
  }

  function knownText(entry, fmt) {
    if (entry.state === "fact") return { cls: "", text: fmt(entry.value) };
    if (entry.state === "claim") return { cls: "claim", text: "says " + fmt(entry.value) };
    return { cls: "unknown", text: "Unknown" };
  }

  function renderNotes(vm) {
    const el = q("#ivNotes");
    if (!el) return;
    if (!vm || vm.loading || !notesOpen) {
      el.classList.add("hidden");
      return;
    }
    el.classList.remove("hidden");
    const k = vm.known;
    const rowsKnown = [
      ["Output", knownText(k.unitsPerHour, function (v) { return Number(v).toFixed(1) + " per hour"; })],
      ["Quality", knownText(k.qualityPct, function (v) { return Number(v).toFixed(1) + "%"; })],
      ["Shows up", knownText(k.reliabilityPct, function (v) { return v + "%"; })],
      ["Best station", knownText(k.preferredStation, function (v) { return STATION_NAMES[v] || v; })],
      ["Accepts from", knownText(k.wageFloor, function (v) { return "$" + v + " an hour"; })]
    ].map(function (r) {
      return "<dt>" + r[0] + '</dt><dd class="' + r[1].cls + '">' + esc(r[1].text) + "</dd>";
    }).join("");

    function group(title, list, emptyText) {
      if (list.length === 0) return "<h4>" + title + '</h4><p class="none">' + emptyText + "</p>";
      return "<h4>" + title + "</h4>" + list.map(function (n) {
        return n.contradicted
          ? '<p class="struck">' + esc(n.text) + "<em>Did not hold up.</em></p>"
          : "<p>" + esc(n.text) + "</p>";
      }).join("");
    }

    el.innerHTML =
      '<div id="ivNotesHead"><strong>Notes: ' + esc(vm.name) + '</strong><button class="ivBtn" data-iv-notes-close type="button">Close <small>N</small></button></div>' +
      '<div id="ivNotesBody">' +
        "<h4>What you know</h4>" + '<dl class="ivKnow">' + rowsKnown + "</dl>" +
        group("Confirmed", vm.notes.facts, "Nothing confirmed yet.") +
        group("Claimed, not verified", vm.notes.claims, "No claims on record.") +
        group("Impressions", vm.notes.impressions, "No impressions yet.") +
      "</div>";
    el.querySelector("[data-iv-notes-close]").addEventListener("click", toggleNotes);
  }

  // ---------- Speech: clip, subtitle and loudness ----------

  function speak(line, speakerName) {
    stopSpeech();
    if (!line) return;
    ensureDom();
    const sub = q("#ivSub");
    sub.innerHTML = "<b>" + esc(speakerName) + "</b>" + esc(line.text);
    sub.classList.remove("hidden");
    rootEl.classList.add("speaking");
    speech.active = true;
    speech.line = { speaker: speakerName, text: line.text, id: line.line };
    speech.t = 0;
    const token = ++speech.token;
    const words = line.text.split(/\s+/).length;
    const readMs = Math.max(1800, Math.round(words / 2.6 * 1000) + 500);
    const clipPath = "audio/interviews/" + line.line.split(".")[0] + "/" + line.line + ".mp3";
    let usingClip = false;

    if (!cfg.isMuted() && hasClip(clipPath)) {
      usingClip = true;
      if (!audioEl) {
        audioEl = new Audio();
        audioEl.preload = "auto";
        attachAnalyser();
      }
      audioEl.onended = function () { if (token === speech.token) finishSpeech(token, 350); };
      audioEl.onerror = function () { if (token === speech.token) finishSpeech(token, readMs); };
      audioEl.src = clipPath;
      const p = audioEl.play();
      if (p && p.catch) p.catch(function () { if (token === speech.token) finishSpeech(token, readMs); });
    }
    if (!usingClip) finishSpeech(token, readMs);
  }

  function attachAnalyser() {
    try {
      const Ctx = root.AudioContext || root.webkitAudioContext;
      if (!Ctx) return;
      audioCtx = new Ctx();
      const src = audioCtx.createMediaElementSource(audioEl);
      analyser = audioCtx.createAnalyser();
      analyser.fftSize = 256;
      analyserBuf = new Uint8Array(analyser.fftSize);
      src.connect(analyser);
      analyser.connect(audioCtx.destination);
    } catch (_) {
      analyser = null;
    }
  }

  function finishSpeech(token, afterMs) {
    if (speech.timer) clearTimeout(speech.timer);
    speech.until = afterMs;
    speech.timer = setTimeout(function () {
      if (token !== speech.token) return;
      stopSpeech();
    }, afterMs);
  }

  function stopSpeech() {
    speech.token++;
    if (speech.timer) { clearTimeout(speech.timer); speech.timer = null; }
    if (audioEl) { try { audioEl.pause(); } catch (_) {} }
    speech.active = false;
    speech.amp = 0;
    speech.line = null;
    const sub = q("#ivSub");
    if (sub) sub.classList.add("hidden");
    if (rootEl) rootEl.classList.remove("speaking");
  }

  function currentAmplitude(dt) {
    if (!speech.active) {
      speech.amp += (0 - speech.amp) * Math.min(1, dt * 10);
      return speech.amp;
    }
    speech.t += dt;
    let target;
    if (analyser && audioEl && !audioEl.paused) {
      analyser.getByteTimeDomainData(analyserBuf);
      let sum = 0;
      for (let i = 0; i < analyserBuf.length; i++) {
        const v = (analyserBuf[i] - 128) / 128;
        sum += v * v;
      }
      target = Math.min(1, Math.sqrt(sum / analyserBuf.length) * 4.2);
    } else {
      // No clip yet: a syllable-rate envelope so the character still moves while the subtitle shows.
      const syll = Math.sin(speech.t * 13.2) * 0.5 + 0.5;
      const phrase = Math.sin(speech.t * 2.1 + 0.6) * 0.5 + 0.5;
      target = syll * (0.35 + 0.45 * phrase);
    }
    speech.amp += (target - speech.amp) * Math.min(1, dt * 18);
    return speech.amp;
  }

  // Called by a scene every frame for the character in conversation, after the scene has posed the head.
  // Uses the jaw, eyelid and eye nodes when the rig has them; otherwise adds a slight nod to the head pivot.
  function driveSpeech(actor, dt) {
    if (!actor) return;
    let rig = actor._ivRig;
    if (!rig) {
      rig = actor._ivRig = { jaw: null, lids: [], jawRest: 0, blinkIn: 2.5, blink: 0 };
      if (actor.root && actor.root.traverse) {
        actor.root.traverse(function (o) {
          const n = (o.name || "").toLowerCase();
          if (!rig.jaw && /(^|[_.])jaw/.test(n) && !o.isMesh) { rig.jaw = o; rig.jawRest = o.rotation.x; }
          else if (/(^|[_.])(lid|eyelid|blink)/.test(n) && !o.isMesh) rig.lids.push({ node: o, rest: o.rotation.x });
        });
      }
    }
    const amp = currentAmplitude(dt);
    if (rig.jaw) rig.jaw.rotation.x = rig.jawRest + amp * 0.20;
    if (actor.head) actor.head.rotation.x += amp * 0.035 * (rig.jaw ? 0.5 : 1.0);
    if (rig.lids.length > 0) {
      rig.blinkIn -= dt;
      if (rig.blinkIn <= 0) { rig.blink = 0.16; rig.blinkIn = 2.4 + ((speech.t * 7.3) % 2.6); }
      rig.blink = Math.max(0, rig.blink - dt);
      const closed = rig.blink > 0 ? Math.sin((rig.blink / 0.16) * Math.PI) : 0;
      for (let i = 0; i < rig.lids.length; i++) rig.lids[i].node.rotation.x = rig.lids[i].rest + closed * 0.5;
    }
  }

  // ---------- Conversation flow ----------

  function open(options) {
    if (!IV || !cfg.getState || !cfg.setState) return false;
    const characterId = options.characterId;
    if (!IV.isScripted(characterId)) return false;
    ensureDom();
    session = {
      characterId: characterId,
      topicId: null,
      mode: "questions",
      onOffer: options.onOffer || null,
      onQuestions: options.onQuestions || null,
      onClose: options.onClose || null,
      onChange: options.onChange || null
    };
    notesOpen = false;
    cfg.setState(IV.ensureInterviewState(cfg.getState(), options.seed));
    bindKeys();
    render();
    loadCharacter(characterId).then(function (data) {
      if (!session || session.characterId !== characterId) return;
      if (!data) { enterOffer(); return; }
      session.topicId = data.topics[0].id;
      render();
      const asked = (state().interviews.asked[characterId] || []).length;
      if (asked === 0) speak(data.greeting, data.name);
    });
    return true;
  }

  function loadCharacter(characterId) {
    const have = IV.getCharacter(characterId);
    if (have) return Promise.resolve(have);
    return fetch("interviews_data/" + characterId + ".json")
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data) return null;
        const res = IV.registerCharacter(data);
        return res.ok ? data : null;
      })
      .catch(function () { return null; });
  }

  function setTopic(topicId) {
    if (!session) return;
    session.topicId = topicId;
    hideTip();
    render();
  }

  function askQuestion(questionId) {
    if (!session || session.mode !== "questions") return;
    const data = IV.getCharacter(session.characterId);
    const res = IV.ask(state(), session.characterId, questionId);
    if (!res.ok) return;
    cfg.setState(res.state);
    hideTip();
    speak(res.answer, data.name);
    session.notice = departureNotice(res);
    if (session.onChange) session.onChange(res);
    render();
  }

  function departureNotice(res) {
    if (!res.departed || res.departed.length === 0) return "";
    const pool = (res.state.act2 && res.state.act2.dailyPool) || [];
    const names = res.departed.map(function (id) {
      const c = pool.find(function (p) { return p.id === id; });
      return c ? c.name : id;
    });
    return names.join(" and ") + " left with another crew while you talked.";
  }

  function enterOffer() {
    if (!session) return;
    session.mode = "offer";
    hideTip();
    render();
    if (session.onOffer) session.onOffer();
  }

  function toggleNotes() {
    notesOpen = !notesOpen;
    render();
  }

  // Ends the conversation from inside the UI (End button or Esc) and tells the scene.
  function end() {
    if (!session) return;
    const cb = session.onClose;
    close();
    if (cb) cb();
  }

  // Closes the UI. A scene calls this when it ends the conversation itself.
  function close() {
    if (!session) return;
    const characterId = session.characterId;
    const data = IV.getCharacter(characterId);
    const onChange = session.onChange;
    session = null;
    notesOpen = false;
    unbindKeys();
    hideTip();
    const s = state();
    if (s && s.interviews) {
      const res = IV.endConversation(s, characterId);
      cfg.setState(res.state);
      const cand = ((res.state.act2 && res.state.act2.dailyPool) || []).find(function (c) { return c.id === characterId; });
      if (data && data.farewell && cand && cand.status !== "hired" && res.departed.indexOf(characterId) === -1) {
        speak(data.farewell, data.name);
      } else {
        stopSpeech();
      }
      if (onChange) onChange(res);
    }
    render();
  }

  function bindKeys() {
    if (keyHandler) return;
    keyHandler = function (e) {
      if (!session) return;
      const ae = document.activeElement;
      if (ae && (ae.tagName === "INPUT" || ae.tagName === "TEXTAREA" || ae.tagName === "SELECT")) return;
      const k = e.key.toLowerCase();
      if (k === "escape") {
        e.preventDefault();
        e.stopImmediatePropagation();
        if (notesOpen) toggleNotes(); else end();
        return;
      }
      if (k === "n") { e.stopImmediatePropagation(); toggleNotes(); return; }
      if (session.mode !== "questions") return;
      if (k === "tab") {
        e.preventDefault();
        e.stopImmediatePropagation();
        const data = IV.getCharacter(session.characterId);
        if (!data) return;
        const ids = data.topics.map(function (t) { return t.id; });
        const step = e.shiftKey ? ids.length - 1 : 1;
        setTopic(ids[(ids.indexOf(session.topicId) + step) % ids.length]);
        return;
      }
      if (k >= "1" && k <= "6") {
        const vm = getViewModel();
        const item = vm && vm.questions ? vm.questions[Number(k) - 1] : null;
        if (item) { e.preventDefault(); e.stopImmediatePropagation(); askQuestion(item.id); }
      }
    };
    window.addEventListener("keydown", keyHandler, true);
  }

  function unbindKeys() {
    if (!keyHandler) return;
    window.removeEventListener("keydown", keyHandler, true);
    keyHandler = null;
  }

  // Removes every DOM node, listener and audio object this file created.
  function dispose() {
    session = null;
    unbindKeys();
    stopSpeech();
    if (audioEl) { audioEl.removeAttribute("src"); audioEl = null; }
    if (audioCtx) { try { audioCtx.close(); } catch (_) {} audioCtx = null; analyser = null; analyserBuf = null; }
    document.body.classList.remove("ivOpen");
    if (rootEl && rootEl.parentNode) rootEl.parentNode.removeChild(rootEl);
    if (styleEl && styleEl.parentNode) styleEl.parentNode.removeChild(styleEl);
    rootEl = null;
    styleEl = null;
  }

  root.EPIPHANY_INTERVIEWS_UI = {
    configure: configure,
    open: open,
    close: close,
    isOpen: function () { return !!session; },
    refresh: function () { if (session) render(); },
    getMode: function () { return session ? session.mode : null; },
    getViewModel: getViewModel,
    isSpeaking: function () { return speech.active; },
    driveSpeech: driveSpeech,
    dispose: dispose
  };
})(typeof globalThis !== "undefined" ? globalThis : this);
