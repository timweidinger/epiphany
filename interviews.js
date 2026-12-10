/* Epiphany: character interviews. Pure logic, no DOM.
 * Authored questions and answers live in interviews_data/<character_id>.json. Nothing here calls a model or a network service.
 * Browser (window.EPIPHANY_INTERVIEWS) + Node CommonJS compatible. See INTERVIEWS.md.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_INTERVIEWS = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const STATE_VERSION = 1;
  const LOT_OPEN_MIN = 390; // 6:30 AM in minutes since midnight
  const MAX_VISIBLE_QUESTIONS = 6;
  const RAPPORT_LIMIT = 3;
  const LEVERAGE_LIMIT = 0.08;
  const NOTE_KINDS = ["fact", "claim", "impression"];
  const LINE_ID_RE = /^[a-z0-9_]+(\.[a-z0-9_]+)+$/;

  // What an interview can reveal, per kind of character.
  const KNOWABLE = {
    day_laborer: ["unitsPerHour", "qualityPct", "reliabilityPct", "preferredStation", "wageFloor"]
  };

  // Hidden true values per character and variant. The first variant of each character keeps the values the game
  // used before interviews existed (stats: {} means "roster values"). leavesAtMin counts from 6:30 AM.
  // scripted: true means interviews_data/<id>.json exists and the character can be interviewed.
  const CAST = {
    carlos_m: {
      kind: "day_laborer",
      scripted: true,
      variants: [
        { key: "steady", weight: 3, leavesAtMin: 26, stats: {} },
        {
          key: "rusty",
          weight: 2,
          leavesAtMin: 44,
          stats: { unitsPerHour: 2.1, qualityPct: 93.5, reliabilityPct: 97, minAcceptRatio: 0.86, walkOffRatio: 0.78, preferredStation: "prep_deburr" }
        }
      ]
    },
    marek_p: { kind: "day_laborer", scripted: false, variants: [{ key: "base", weight: 1, leavesAtMin: 14, stats: {} }] },
    elena_s: { kind: "day_laborer", scripted: false, variants: [{ key: "base", weight: 1, leavesAtMin: 20, stats: {} }] },
    devon_r: { kind: "day_laborer", scripted: false, variants: [{ key: "base", weight: 1, leavesAtMin: 32, stats: {} }] },
    hector_v: { kind: "day_laborer", scripted: false, variants: [{ key: "base", weight: 1, leavesAtMin: 38, stats: {} }] },
    big_ray: { kind: "day_laborer", scripted: false, variants: [{ key: "base", weight: 1, leavesAtMin: 46, stats: {} }] },
    jules_d: { kind: "day_laborer", scripted: false, variants: [{ key: "base", weight: 1, leavesAtMin: 52, stats: {} }] },
    toby_k: { kind: "day_laborer", scripted: false, variants: [{ key: "base", weight: 1, leavesAtMin: 75, stats: {} }] }
  };

  const registry = {};

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function hashString(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  function pickVariant(seed, characterId) {
    const variants = CAST[characterId].variants;
    let total = 0;
    for (let i = 0; i < variants.length; i++) total += variants[i].weight;
    // Mix the seed and the id so one character's variant says nothing about another's.
    let x = hashString(String(seed) + ":" + characterId);
    x ^= x >>> 15;
    x = Math.imul(x, 2246822519) >>> 0;
    x ^= x >>> 13;
    let roll = ((x >>> 0) / 4294967296) * total;
    for (let i = 0; i < variants.length; i++) {
      roll -= variants[i].weight;
      if (roll < 0) return variants[i].key;
    }
    return variants[0].key;
  }

  function getVariant(state, characterId) {
    const cast = CAST[characterId];
    if (!cast) return null;
    const iv = state && state.interviews;
    const key = iv && iv.variants ? iv.variants[characterId] : null;
    return cast.variants.find(function (v) { return v.key === key; }) || cast.variants[0];
  }

  function createInterviewState(seed, day) {
    const s = Math.abs(Math.floor(Number(seed) || 1)) || 1;
    const variants = {};
    Object.keys(CAST).forEach(function (id) { variants[id] = pickVariant(s, id); });
    return {
      v: STATE_VERSION,
      seed: s,
      variants: variants,
      asked: {},
      flags: {},
      notes: {},
      known: {},
      claimed: {},
      rapport: {},
      leverage: {},
      lotDay: day || 1,
      lotMinutes: 0,
      minutesSpent: 0
    };
  }

  // Returns a copy of the sim state that has interview state. Call once on a new game or when the lot opens.
  function ensureInterviewState(state, seed) {
    const s = clone(state);
    if (!s.interviews || s.interviews.v !== STATE_VERSION) {
      s.interviews = createInterviewState(seed, s.day || 1);
    }
    const iv = s.interviews;
    Object.keys(CAST).forEach(function (id) {
      if (!iv.variants[id]) iv.variants[id] = pickVariant(iv.seed, id);
    });
    if (iv.lotDay !== (s.day || 1)) {
      iv.lotDay = s.day || 1;
      iv.lotMinutes = 0;
    }
    return s;
  }

  // ---------- Data registry and validation ----------

  function answerMatches(answer, variantKey, flags) {
    const when = answer.when || {};
    if (when.variant && when.variant.indexOf(variantKey) === -1) return false;
    const need = when.flags || [];
    for (let i = 0; i < need.length; i++) if (flags.indexOf(need[i]) === -1) return false;
    const block = when.not_flags || [];
    for (let i = 0; i < block.length; i++) if (flags.indexOf(block[i]) !== -1) return false;
    return true;
  }

  function selectAnswer(question, variantKey, flags) {
    for (let i = 0; i < question.answers.length; i++) {
      if (answerMatches(question.answers[i], variantKey, flags)) return question.answers[i];
    }
    return null;
  }

  function requirementsMet(question, asked, flags) {
    const req = question.requires || {};
    const needAsked = req.asked || [];
    for (let i = 0; i < needAsked.length; i++) if (asked.indexOf(needAsked[i]) === -1) return false;
    const needFlags = req.flags || [];
    for (let i = 0; i < needFlags.length; i++) if (flags.indexOf(needFlags[i]) === -1) return false;
    return true;
  }

  function isFollowUp(question) {
    const req = question.requires || {};
    return ((req.asked || []).length + (req.flags || []).length) > 0;
  }

  // Walks every order of questions that can change what is visible, for one variant.
  // Returns { questions: Set of reachable ids, lines: Set of reachable line ids, maxVisible: { topicId: n } }.
  function exploreVariant(data, variantKey) {
    const gating = {};
    data.questions.forEach(function (q) {
      ((q.requires && q.requires.asked) || []).forEach(function (id) { gating[id] = true; });
    });
    const reachedQuestions = new Set();
    const reachedLines = new Set();
    const maxVisible = {};
    const seen = new Set();
    const stack = [{ asked: [], flags: [] }];
    while (stack.length > 0) {
      const cur = stack.pop();
      const sig = cur.asked.slice().sort().join(",") + "|" + cur.flags.slice().sort().join(",");
      if (seen.has(sig)) continue;
      seen.add(sig);
      const perTopic = {};
      for (let i = 0; i < data.questions.length; i++) {
        const q = data.questions[i];
        if (!requirementsMet(q, cur.asked, cur.flags)) continue;
        const ans = selectAnswer(q, variantKey, cur.flags);
        if (!ans) continue;
        perTopic[q.topic] = (perTopic[q.topic] || 0) + 1;
        reachedQuestions.add(q.id);
        reachedLines.add(ans.line);
        const sets = ans.sets || [];
        const changesState = gating[q.id] || sets.some(function (f) { return cur.flags.indexOf(f) === -1; });
        if (!changesState || cur.asked.indexOf(q.id) !== -1) continue;
        const nextFlags = cur.flags.slice();
        sets.forEach(function (f) { if (nextFlags.indexOf(f) === -1) nextFlags.push(f); });
        stack.push({ asked: cur.asked.concat([q.id]), flags: nextFlags });
      }
      Object.keys(perTopic).forEach(function (t) {
        maxVisible[t] = Math.max(maxVisible[t] || 0, perTopic[t]);
      });
    }
    return { questions: reachedQuestions, lines: reachedLines, maxVisible: maxVisible };
  }

  // Returns a list of problems. An empty list means the character file is valid.
  function validateCharacter(data) {
    const errors = [];
    function err(msg) { errors.push((data && data.id ? data.id : "?") + ": " + msg); }
    if (!data || typeof data !== "object") return ["character file is not an object"];
    const cast = CAST[data.id];
    if (!cast) { err("id is not in the CAST table of interviews.js"); return errors; }
    if (data.kind !== cast.kind) err("kind '" + data.kind + "' does not match CAST kind '" + cast.kind + "'");
    if (!data.name) err("missing name");
    if (!data.voice_brief) err("missing voice_brief");
    const variantKeys = cast.variants.map(function (v) { return v.key; });
    const knowable = KNOWABLE[cast.kind] || [];
    const topicIds = (data.topics || []).map(function (t) { return t.id; });
    if (topicIds.length === 0) err("no topics");
    (data.topics || []).forEach(function (t) {
      if (!t.id || !t.label || !t.icon) err("topic needs id, label and icon");
    });

    const lineIds = {};
    function checkLine(holder, where) {
      if (!holder || !holder.line) { err(where + " has no line id"); return; }
      if (!LINE_ID_RE.test(holder.line)) err(where + " line id '" + holder.line + "' has invalid characters");
      if (holder.line.indexOf(data.id + ".") !== 0) err(where + " line id '" + holder.line + "' must start with '" + data.id + ".'");
      if (lineIds[holder.line]) err("duplicate line id '" + holder.line + "'");
      lineIds[holder.line] = true;
      if (!holder.text || !String(holder.text).trim()) err(where + " has no text");
      if (holder.text && holder.text.length > 300) err(where + " text is longer than 300 characters; split it into two lines");
    }
    checkLine(data.greeting, "greeting");
    if (data.farewell) checkLine(data.farewell, "farewell");

    const questionIds = {};
    const allFlags = {};
    const noteKeys = {};
    const questions = Array.isArray(data.questions) ? data.questions : [];
    if (questions.length === 0) err("no questions");
    questions.forEach(function (q) {
      (q.answers || []).forEach(function (a) {
        (a.sets || []).forEach(function (f) { allFlags[f] = true; });
        (a.notes || []).forEach(function (n) { if (n.key) noteKeys[n.key] = true; });
      });
    });
    questions.forEach(function (q) {
      const where = "question '" + q.id + "'";
      if (!q.id) { err("a question has no id"); return; }
      if (questionIds[q.id]) err("duplicate question id '" + q.id + "'");
      questionIds[q.id] = true;
      if (topicIds.indexOf(q.topic) === -1) err(where + " has unknown topic '" + q.topic + "'");
      if (!q.ask) err(where + " has no ask text");
      if (q.ask && q.ask.length > 44) err(where + " ask text is longer than 44 characters");
      if (!q.detail) err(where + " has no detail text for the tooltip");
      if (!(q.minutes >= 1 && q.minutes <= 8)) err(where + " minutes must be 1 to 8");
      if (!Array.isArray(q.answers) || q.answers.length === 0) { err(where + " has no answer"); return; }
      q.answers.forEach(function (a, idx) {
        const aw = where + " answer " + (idx + 1);
        checkLine(a, aw);
        const when = a.when || {};
        (when.variant || []).forEach(function (v) {
          if (variantKeys.indexOf(v) === -1) err(aw + " names unknown variant '" + v + "'");
        });
        (when.flags || []).concat(when.not_flags || []).forEach(function (f) {
          if (!allFlags[f]) err(aw + " depends on flag '" + f + "' that no answer sets");
        });
        (a.notes || []).forEach(function (n) {
          if (NOTE_KINDS.indexOf(n.kind) === -1) err(aw + " note kind '" + n.kind + "' is invalid");
          if (!n.text) err(aw + " note has no text");
          if (n.fact_text && !(n.kind === "claim" && n.key)) err(aw + " note fact_text needs kind 'claim' and a key");
        });
        (a.reveals || []).forEach(function (k) {
          if (knowable.indexOf(k) === -1) err(aw + " reveals unknown value '" + k + "'");
        });
        Object.keys(a.claims || {}).forEach(function (k) {
          if (knowable.indexOf(k) === -1) err(aw + " claims unknown value '" + k + "'");
        });
        (a.confirms || []).concat(a.contradicts || []).forEach(function (k) {
          if (!noteKeys[k]) err(aw + " refers to note key '" + k + "' that no note has");
        });
      });
    });
    questions.forEach(function (q) {
      const req = q.requires || {};
      (req.asked || []).forEach(function (id) {
        if (!questionIds[id]) err("question '" + q.id + "' requires unknown question '" + id + "'");
      });
      (req.flags || []).forEach(function (f) {
        if (!allFlags[f]) err("question '" + q.id + "' requires flag '" + f + "' that no answer sets");
      });
    });
    if (errors.length > 0) return errors;

    const lineReached = {};
    variantKeys.forEach(function (vk) {
      const reach = exploreVariant(data, vk);
      questions.forEach(function (q) {
        const hasAnswerForVariant = q.answers.some(function (a) {
          return !a.when || !a.when.variant || a.when.variant.indexOf(vk) !== -1;
        });
        if (hasAnswerForVariant && !reach.questions.has(q.id)) {
          err("question '" + q.id + "' is unreachable in variant '" + vk + "'");
        }
        if (!isFollowUp(q) && !selectAnswer(q, vk, [])) {
          err("question '" + q.id + "' has no opening answer in variant '" + vk + "'");
        }
      });
      reach.lines.forEach(function (l) { lineReached[l] = true; });
      Object.keys(reach.maxVisible).forEach(function (t) {
        if (reach.maxVisible[t] > MAX_VISIBLE_QUESTIONS) {
          err("topic '" + t + "' can show " + reach.maxVisible[t] + " questions in variant '" + vk + "' (limit " + MAX_VISIBLE_QUESTIONS + ")");
        }
      });
    });
    questions.forEach(function (q) {
      q.answers.forEach(function (a) {
        if (!lineReached[a.line]) err("line '" + a.line + "' can never be spoken");
      });
    });
    return errors;
  }

  function registerCharacter(data) {
    const errors = validateCharacter(data);
    if (errors.length > 0) return { ok: false, errors: errors };
    registry[data.id] = data;
    return { ok: true, errors: [] };
  }

  function getCharacter(characterId) {
    return registry[characterId] || null;
  }

  function isScripted(characterId) {
    return !!(CAST[characterId] && CAST[characterId].scripted);
  }

  // ---------- Conversation ----------

  function listOf(map, characterId) {
    if (!map[characterId]) map[characterId] = [];
    return map[characterId];
  }

  function getTopics(state, characterId) {
    const data = registry[characterId];
    if (!data) return [];
    return data.topics.map(function (t) {
      const qs = getQuestions(state, characterId, t.id);
      return {
        id: t.id,
        label: t.label,
        icon: t.icon,
        total: qs.length,
        unasked: qs.filter(function (q) { return !q.asked; }).length
      };
    });
  }

  // Visible questions for a topic: unasked follow-ups first, then the rest in authored order.
  function getQuestions(state, characterId, topicId) {
    const data = registry[characterId];
    const iv = state && state.interviews;
    if (!data || !iv) return [];
    const asked = iv.asked[characterId] || [];
    const flags = iv.flags[characterId] || [];
    const variantKey = getVariant(state, characterId).key;
    const out = [];
    for (let i = 0; i < data.questions.length; i++) {
      const q = data.questions[i];
      if (q.topic !== topicId) continue;
      if (!requirementsMet(q, asked, flags)) continue;
      if (!selectAnswer(q, variantKey, flags)) continue;
      const wasAsked = asked.indexOf(q.id) !== -1;
      out.push({
        id: q.id,
        ask: q.ask,
        detail: q.detail,
        minutes: wasAsked ? 0 : q.minutes,
        asked: wasAsked,
        followUp: isFollowUp(q)
      });
    }
    out.sort(function (a, b) {
      const ra = a.followUp && !a.asked ? 0 : 1;
      const rb = b.followUp && !b.asked ? 0 : 1;
      return ra - rb;
    });
    return out;
  }

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  // Asks one question. Asking again replays the answer and costs no time and has no further effect.
  function ask(state, characterId, questionId) {
    const data = registry[characterId];
    if (!data) return { state: state, ok: false, reason: "No interview script is loaded for this character." };
    const s = ensureInterviewState(state);
    const iv = s.interviews;
    const question = data.questions.find(function (q) { return q.id === questionId; });
    const asked = listOf(iv.asked, characterId);
    const flags = listOf(iv.flags, characterId);
    if (!question || !requirementsMet(question, asked, flags)) {
      return { state: s, ok: false, reason: "That question is not available." };
    }
    const variantKey = getVariant(s, characterId).key;
    const answer = selectAnswer(question, variantKey, flags);
    if (!answer) return { state: s, ok: false, reason: "That question is not available." };

    const spoken = { line: answer.line, text: answer.text, delivery: answer.delivery || "" };
    if (asked.indexOf(questionId) !== -1) {
      return { state: s, ok: true, repeat: true, answer: spoken, minutes: 0, newNotes: [], unlocked: [], departed: [] };
    }

    const before = visibleIds(data, variantKey, asked, flags);
    asked.push(questionId);
    (answer.sets || []).forEach(function (f) { if (flags.indexOf(f) === -1) flags.push(f); });

    const notes = listOf(iv.notes, characterId);
    (answer.confirms || []).forEach(function (key) {
      notes.forEach(function (n) {
        if (n.key !== key || n.kind !== "claim" || n.contradicted) return;
        n.kind = "fact";
        n.confirmed = true;
        if (n.factText) { n.text = n.factText; delete n.factText; }
      });
    });
    (answer.contradicts || []).forEach(function (key) {
      notes.forEach(function (n) { if (n.key === key && n.kind === "claim") n.contradicted = true; });
    });
    const newNotes = [];
    (answer.notes || []).forEach(function (n) {
      const note = { kind: n.kind, text: n.text, q: questionId };
      if (n.key) note.key = n.key;
      if (n.fact_text) note.factText = n.fact_text;
      notes.push(note);
      newNotes.push(note);
    });

    if (!iv.known[characterId]) iv.known[characterId] = {};
    if (!iv.claimed[characterId]) iv.claimed[characterId] = {};
    Object.keys(answer.claims || {}).forEach(function (k) {
      iv.claimed[characterId][k] = answer.claims[k];
      if (iv.known[characterId][k] !== "fact") iv.known[characterId][k] = "claim";
    });
    (answer.reveals || []).forEach(function (k) { iv.known[characterId][k] = "fact"; });

    iv.rapport[characterId] = clamp((iv.rapport[characterId] || 0) + (answer.rapport || 0), -RAPPORT_LIMIT, RAPPORT_LIMIT);
    iv.leverage[characterId] = Number(clamp((iv.leverage[characterId] || 0) + (answer.leverage || 0), 0, LEVERAGE_LIMIT).toFixed(3));

    const minutes = question.minutes;
    const clockRes = advanceClock(s, minutes, characterId);

    const after = visibleIds(data, variantKey, asked, flags);
    const unlocked = after.filter(function (id) { return before.indexOf(id) === -1; });

    return {
      state: s,
      ok: true,
      repeat: false,
      answer: spoken,
      minutes: minutes,
      newNotes: newNotes,
      unlocked: unlocked,
      departed: clockRes.departed
    };
  }

  function visibleIds(data, variantKey, asked, flags) {
    const ids = [];
    for (let i = 0; i < data.questions.length; i++) {
      const q = data.questions[i];
      if (requirementsMet(q, asked, flags) && selectAnswer(q, variantKey, flags)) ids.push(q.id);
    }
    return ids;
  }

  // ---------- Clock and the lot ----------

  // Single place where interview time is spent. Mutates s. inConversationWith stays at the lot while you talk.
  function advanceClock(s, minutes, inConversationWith) {
    const iv = s.interviews;
    iv.lotMinutes += minutes;
    iv.minutesSpent += minutes;
    return { departed: markDepartures(s, inConversationWith) };
  }

  function formatClock(totalMinutes) {
    const m = ((Math.round(totalMinutes) % 1440) + 1440) % 1440;
    const h24 = Math.floor(m / 60);
    const mm = m % 60;
    const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
    return h12 + ":" + (mm < 10 ? "0" : "") + mm + (h24 < 12 ? " AM" : " PM");
  }

  function getLotClock(state) {
    const iv = state && state.interviews;
    const minutes = iv ? iv.lotMinutes : 0;
    return { minutes: minutes, label: formatClock(LOT_OPEN_MIN + minutes) };
  }

  // Marks pool candidates whose ride has come as gone. Mutates s. Returns the ids that left on this call.
  function markDepartures(s, exceptId) {
    const pool = (s.act2 && s.act2.dailyPool) || [];
    if (!s.interviews || (s.act2 && s.act2.poolDay !== s.interviews.lotDay)) return [];
    return markDeparturesInPool(s, pool, exceptId);
  }

  function markDeparturesInPool(s, pool, exceptId) {
    const iv = s.interviews;
    const departed = [];
    for (let i = 0; i < pool.length; i++) {
      const cand = pool[i];
      if (cand.id === exceptId || !CAST[cand.id]) continue;
      if (cand.status !== "available" && cand.status !== "countered") continue;
      const leaves = getVariant(s, cand.id).leavesAtMin;
      if (iv.lotMinutes >= leaves) {
        cand.status = "walked";
        cand.leftForJob = true;
        cand.lastQuote = "Left with another crew at " + formatClock(LOT_OPEN_MIN + leaves) + ".";
        departed.push(cand.id);
      }
    }
    return departed;
  }

  // Ends a conversation: the person you were talking to can now leave if their ride has come.
  function endConversation(state, characterId) {
    const s = ensureInterviewState(state);
    return { state: s, ok: true, departed: markDepartures(s, null) };
  }

  // Hook for act2_hustle.js buildDailyPoolArray: replaces roster values with the variant's true values.
  // Does nothing for a game that has no interview state, so older saves and tests keep the roster values.
  function applyVariantsToPool(state, pool) {
    if (!state || !state.interviews) return pool;
    for (let i = 0; i < pool.length; i++) {
      const cand = pool[i];
      if (!CAST[cand.id]) continue;
      const stats = getVariant(state, cand.id).stats;
      Object.keys(stats).forEach(function (k) { cand[k] = stats[k]; });
    }
    // Rebuilding the pool later the same morning does not bring back people who already left.
    if (state.interviews.lotDay === (state.day || 1)) markDeparturesInPool(state, pool, null);
    return pool;
  }

  // Returns a copy of the state whose current daily pool carries the variant values. Use when interview state is
  // created after the pool was built.
  function syncPool(state) {
    const s = clone(state);
    if (s.interviews && s.act2 && Array.isArray(s.act2.dailyPool) && s.act2.poolDay === s.interviews.lotDay) {
      applyVariantsToPool(s, s.act2.dailyPool);
    }
    return s;
  }

  // ---------- What the player knows, and what it changes ----------

  function getNotes(state, characterId) {
    const iv = state && state.interviews;
    const notes = (iv && iv.notes[characterId]) || [];
    return {
      facts: notes.filter(function (n) { return n.kind === "fact"; }),
      claims: notes.filter(function (n) { return n.kind === "claim"; }),
      impressions: notes.filter(function (n) { return n.kind === "impression"; }),
      count: notes.length
    };
  }

  // Each value is { state: "unknown" | "claim" | "fact", value }. A worked shift makes output, quality and
  // reliability facts, because you have then seen the work.
  function getKnownStats(state, characterId) {
    const iv = state && state.interviews;
    const pool = (state && state.act2 && state.act2.dailyPool) || [];
    const crew = (state && state.act2 && state.act2.crew) || [];
    const cand = pool.find(function (c) { return c.id === characterId; }) || null;
    const worker = crew.find(function (c) { return c.id === characterId; }) || null;
    const known = (iv && iv.known[characterId]) || {};
    const claimed = (iv && iv.claimed[characterId]) || {};
    const observed = !!(worker && worker.shiftsWorked >= 1);
    const src = worker || cand || {};
    const out = {};
    function put(key, trueValue, seenOnShift) {
      if (known[key] === "fact" || seenOnShift) out[key] = { state: "fact", value: trueValue };
      else if (known[key] === "claim") out[key] = { state: "claim", value: claimed[key] };
      else out[key] = { state: "unknown", value: null };
    }
    put("unitsPerHour", src.unitsPerHour, observed);
    put("qualityPct", src.qualityPct, observed);
    put("reliabilityPct", src.reliabilityPct, observed);
    put("preferredStation", src.preferredStation, false);
    const floor = cand ? Math.ceil(cand.askRate * effectiveRatios(state, cand).minAcceptRatio) : null;
    put("wageFloor", floor, false);
    return out;
  }

  // True when the game should hide a candidate's numbers until the player learns them.
  function hidesStats(state, characterId) {
    return !!(state && state.interviews && isScripted(characterId));
  }

  function effectiveRatios(state, cand) {
    const iv = state && state.interviews;
    const rapport = iv ? (iv.rapport[cand.id] || 0) : 0;
    const leverage = iv ? (iv.leverage[cand.id] || 0) : 0;
    return {
      minAcceptRatio: Number(clamp(cand.minAcceptRatio - rapport * 0.01 - leverage, 0.70, 1.0).toFixed(3)),
      walkOffRatio: Number(clamp(cand.walkOffRatio - rapport * 0.01, 0.55, 0.97).toFixed(3))
    };
  }

  // Hook for act2_hustle.js negotiateWorker: the ratios a candidate accepts and walks at, after the interview.
  function negotiationRatios(state, cand) {
    if (!state || !state.interviews) return { minAcceptRatio: cand.minAcceptRatio, walkOffRatio: cand.walkOffRatio };
    return effectiveRatios(state, cand);
  }

  // Flat list of every spoken line, for the voice recording.
  function buildVoiceScript(data) {
    const lines = [];
    function push(holder) {
      if (holder) lines.push({ line_id: holder.line, text: holder.text, delivery: holder.delivery || "" });
    }
    push(data.greeting);
    data.questions.forEach(function (q) { q.answers.forEach(push); });
    push(data.farewell);
    return {
      character_id: data.id,
      name: data.name,
      status: data.status || "draft",
      sex: data.sex || "",
      age: data.age || "",
      background: data.background || "",
      voice_brief: data.voice_brief,
      lines: lines
    };
  }

  return {
    STATE_VERSION: STATE_VERSION,
    LOT_OPEN_MIN: LOT_OPEN_MIN,
    MAX_VISIBLE_QUESTIONS: MAX_VISIBLE_QUESTIONS,
    CAST: CAST,
    createInterviewState: createInterviewState,
    ensureInterviewState: ensureInterviewState,
    getVariant: getVariant,
    validateCharacter: validateCharacter,
    registerCharacter: registerCharacter,
    getCharacter: getCharacter,
    isScripted: isScripted,
    getTopics: getTopics,
    getQuestions: getQuestions,
    ask: ask,
    endConversation: endConversation,
    getLotClock: getLotClock,
    formatClock: formatClock,
    applyVariantsToPool: applyVariantsToPool,
    syncPool: syncPool,
    getNotes: getNotes,
    getKnownStats: getKnownStats,
    hidesStats: hidesStats,
    negotiationRatios: negotiationRatios,
    buildVoiceScript: buildVoiceScript
  };
});
