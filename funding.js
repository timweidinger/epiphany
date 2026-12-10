/* Epiphany funding ladder: six rungs from a kitchen table to a Series A boardroom.
 * Pure rules: state in, state out. Research and simplifications are in FUNDING.md.
 * State lives under state.funding (plain JSON). Debts are mirrored into state.loans
 * with managedBy "funding" so the financial summary and valuation keep reading them.
 */
(function (root, factory) {
  const node = typeof module === "object" && module.exports;
  const api = factory(
    node ? require("./sim.js") : root.EPIPHANY_SIM,
    node ? require("./act2_hustle.js") : root.EPIPHANY_ACT2
  );
  if (node) module.exports = api;
  root.EPIPHANY_FUNDING = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (SIM, ACT2) {
  "use strict";

  const FOUNDER_SHARES = 8000000;
  const YES_CONVICTION = 60;
  const MEETING_CONVICTION = 65;
  const DEFAULT_MISSED_DAYS = 10;
  const DEBT_LOCK_DAYS = 90;
  const PITCH_NIGHT_WAIT_DAYS = 14;
  const COVENANT_MIN_DSCR = 1.25;
  const COVENANT_TEST_DAYS = 90;
  const REPORT_EVERY_DAYS = 90;
  const BOARD_VOTE_MIN_USD = 1000000;

  const BACKERS = {
    uncle_ray: { name: "Ray Kowalski", role: "Uncle, retired HVAC contractor", age: 66, invests: true },
    walt_brenner: { name: "Walt Brenner", role: "Retired tool-and-die shop owner", age: 68, invests: true },
    denise_okafor: { name: "Denise Okafor", role: "Owner, 14-person CNC job shop", age: 54, invests: true },
    sal_moretti: { name: "Sal Moretti", role: "Owner, three restaurants", age: 59, invests: true },
    priya_raman: { name: "Dr. Priya Raman", role: "Retired Tier 1 thermal engineer", age: 62, invests: true },
    teresa_novak: { name: "Teresa Novak", role: "Business loan officer, Tri-Shift Community Credit Union", age: 47, invests: false },
    marcus_hill: { name: "Marcus Hill", role: "Program manager, Sawtooth Enterprise Center", age: 34, invests: false },
    dale_whitcomb: { name: "Dale Whitcomb", role: "Finance rep, Kessel Machine Tool", age: 51, invests: false },
    renee_alvarado: { name: "Renee Alvarado", role: "Field agent, Lower Peninsula Manufacturing Extension Center", age: 38, invests: false },
    naomi_castellanos: { name: "Naomi Castellanos", role: "Partner, Bellhousing Capital", age: 44, invests: true },
    frontier_partners: { name: "Motor City Frontier Ventures", role: "Three partners, Series A fund", age: 0, invests: true }
  };

  function q(id, askerId, topic, prompt, proof, honest, bluff) {
    return {
      id: id, askerId: askerId, topic: topic, prompt: prompt,
      options: [
        { label: proof[0], kind: "metric_proof", metricKey: proof[1], threshold: proof[2], passDelta: 20, failDelta: -12, passReply: proof[3], failReply: proof[4] },
        { label: honest[0], kind: "honest", delta: 12, reply: honest[1] },
        { label: bluff[0], kind: "bluff", delta: -18, reply: bluff[1] }
      ]
    };
  }

  const PITCH_NIGHT_QUESTIONS = [
    q("walt_q", "walt_brenner", "Scrap", "How many do you throw away?",
      ["Show the scrap log", "fpyPct", 90, "Nine in ten good on the first try. That is a real bench.", "Your own log says under 90% good. Fix that first."],
      ["Admit the scrap and show the fix", "You know where it goes wrong. Good."],
      ["Say there is no scrap", "Every shop has scrap. Next."]),
    q("denise_q", "denise_okafor", "Cost per part", "What does one valve cost you to make?",
      ["Show kit cost, labor and margin", "grossMarginPct", 30, "Thirty points of margin by hand. A machine only helps.", "That margin is under 30%. You are paying to ship them."],
      ["Walk through the minutes at each station", "You have timed it. Most people have not."],
      ["Say a machine will fix the cost later", "A machine makes bad math faster."]),
    q("sal_q", "sal_moretti", "Cash", "What if your one customer walks?",
      ["Show the paid invoices", "unitsShipped", 6, "Paid on time. That I understand.", "You have barely shipped. Come back with invoices."],
      ["Name the next two buyers you are calling", "One customer is a risk. At least you know it."],
      ["Say the customer is locked in for years", "Nobody is locked in. Ask my landlord."]),
    q("priya_q", "priya_raman", "Validation", "Has it survived a real thermal cycle?",
      ["Show the dyno trace at 82 C", "dynoVerified", 1, "Clean opening curve. No leak. Good data.", "No dyno run on record. A claim is not a test."],
      ["Say there is no life test yet and propose one", "Honest. Ten thousand cycles, then call me."],
      ["Say it is already certified", "By whom? I wrote those test plans."]),
    q("teresa_q", "teresa_novak", "Paperwork", "Is the order in writing?",
      ["Hand over the signed purchase order", "hasSignedPoOrShipped", 1, "Signed, with terms. That is bankable later.", "A phone call is not an order."],
      ["Explain net-30 and the cash gap", "You understand when the cash lands. Good."],
      ["Say a bigger order is promised verbally", "I cannot lend against a promise."])
  ];

  const EQUIPMENT_QUESTIONS = [
    q("dale_q1", "dale_whitcomb", "Work for the machine", "What runs on it, and how many hours a week?",
      ["Show shipped units and backlog", "unitsShipped", 20, "That fills a shift. The machine pays for itself.", "Not enough work yet to cover the payment."],
      ["Lay out the first job and its cycle time", "A real job plan. That works."],
      ["Say orders will come once it is installed", "We repossess machines bought on that plan."]),
    q("dale_q2", "dale_whitcomb", "Down payment", "Can you put ten percent down?",
      ["Show the cash balance", "runwayDays", 15, "You can cover it and still make payroll.", "The down payment would empty your account."],
      ["Ask what happens if a payment is late", "We file a lien. Miss enough and the truck comes."],
      ["Ask for nothing down and a payment holiday", "Not for a new shop."])
  ];

  const GRANT_QUESTIONS = [
    q("renee_q1", "renee_alvarado", "Eligible project", "What equipment is this for?",
      ["Show the quote and the parts it will make", "unitsShipped", 20, "A quote and real production. That is eligible.", "The program is for shops already in production."],
      ["Explain the match: you pay first, we pay half back", "Correct. Most applicants miss that."],
      ["Ask for the money up front", "It is a reimbursement. There is no advance."]),
    q("renee_q2", "renee_alvarado", "Reporting", "Can you file the spending report within 30 days?",
      ["Show your books are current", "readinessScore", 40, "Clean records. The report will be easy.", "Your records are thin. The report will be hard."],
      ["Ask what the report needs", "Invoices, proof of payment, a photo of the machine."],
      ["Say reports are a formality", "Miss it and the award is canceled."])
  ];

  function existingQuestions(investorId, count, askerId) {
    const inv = ACT2.INVESTORS.find(function (x) { return x.id === investorId; });
    return inv.questions.slice(0, count).map(function (item) {
      const copy = JSON.parse(JSON.stringify(item));
      copy.askerId = askerId;
      return copy;
    });
  }

  const RUNGS = [
    { id: "kitchen_table", step: 1, name: "Kitchen table", place: "Uncle Ray's kitchen", backers: ["uncle_ray"], minConviction: 50,
      questions: function () { return existingQuestions("uncle_ray", 2, "uncle_ray"); } },
    { id: "pitch_night", step: 2, name: "Second Shift Pitch Night", place: "Sawtooth Enterprise Center, meeting room",
      backers: ["walt_brenner", "denise_okafor", "sal_moretti", "priya_raman", "teresa_novak"], minConviction: YES_CONVICTION,
      questions: function () { return PITCH_NIGHT_QUESTIONS; } },
    { id: "lender_desk", step: 3, name: "Lender's desk", place: "Tri-Shift Community Credit Union", backers: ["teresa_novak"], minConviction: MEETING_CONVICTION,
      questions: function () { return existingQuestions("sba_bank", 3, "teresa_novak"); } },
    { id: "equipment", step: 4, name: "Machine financing", place: "Your shop floor", backers: ["dale_whitcomb"], minConviction: 55,
      questions: function () { return EQUIPMENT_QUESTIONS; } },
    { id: "grant", step: 4, name: "Shop Floor Modernization Grant", place: "Lower Peninsula Manufacturing Extension Center", backers: ["renee_alvarado"], minConviction: 55,
      questions: function () { return GRANT_QUESTIONS; } },
    { id: "seed", step: 5, name: "Seed round", place: "Your shop floor", backers: ["naomi_castellanos"], minConviction: MEETING_CONVICTION,
      questions: function () { return existingQuestions("great_lakes_angels", 4, "naomi_castellanos"); } },
    { id: "series_a", step: 6, name: "Series A", place: "18th floor boardroom, Detroit", backers: ["frontier_partners"], minConviction: MEETING_CONVICTION,
      questions: function () { return existingQuestions("motor_city_vc", 4, "frontier_partners"); } }
  ];

  function clone(obj) { return JSON.parse(JSON.stringify(obj)); }
  function money(n) { return Number(Number(n).toFixed(2)); }
  function roundTo(n, step) { return Math.round(n / step) * step; }
  function clamp(n, lo, hi) { return Math.max(lo, Math.min(hi, n)); }
  function rungById(id) { return RUNGS.find(function (r) { return r.id === id; }); }

  function addLog(s, msg) {
    if (!Array.isArray(s.log)) s.log = [];
    s.log.unshift("Day " + (s.day || 1) + ": " + msg);
    if (s.log.length > 40) s.log.length = 40;
  }

  function createDefaultFundingState() {
    return {
      version: 1,
      closed: [],
      shares: { founder: FOUNDER_SHARES, pool: 0, holders: [] },
      safes: [],
      board: { founder: 2, investor: 0, independent: 0 },
      debts: [],
      grant: null,
      trust: { uncle_ray: 100 },
      burned: [],
      retryDay: {},
      session: null,
      lenderRateCutPct: 0,
      debtLockUntilDay: 0,
      repossessed: [],
      reporting: { nextDueDay: 0, missed: 0 },
      covenantWindow: null,
      raised: { equityUsd: 0, debtUsd: 0, grantUsd: 0, giftUsd: 0 }
    };
  }

  const OLD_ROUND_TO_RUNG = { uncle_ray: "kitchen_table", great_lakes_angels: "pitch_night", sba_bank: "lender_desk", motor_city_vc: "series_a" };

  function ensureFundingState(state) {
    const s = ACT2.ensureAct2State(state);
    if (s.funding) return s;
    s.funding = createDefaultFundingState();
    const old = s.act2.closedRounds || [];
    for (let i = 0; i < old.length; i++) {
      const r = old[i];
      const rungId = OLD_ROUND_TO_RUNG[r.investorId];
      if (!rungId) continue;
      s.funding.closed.push({ rungId: rungId, day: r.closedDay || 1, amountUsd: r.checkSize, kind: "legacy" });
      if (r.equityPct > 0) {
        const total = totalShares(s.funding);
        const add = Math.round(total * (r.equityPct / 100) / (1 - r.equityPct / 100));
        s.funding.shares.holders.push({ id: r.investorId, name: r.name, shares: add, investedUsd: r.checkSize });
        s.funding.raised.equityUsd += r.checkSize;
      } else {
        s.funding.raised.debtUsd += r.checkSize;
      }
    }
    return s;
  }

  // ---- Ownership -------------------------------------------------------

  function totalShares(f) {
    let t = f.shares.founder + f.shares.pool;
    for (let i = 0; i < f.shares.holders.length; i++) t += f.shares.holders[i].shares;
    return t;
  }

  function safeFraction(f) {
    let p = 0;
    for (let i = 0; i < f.safes.length; i++) p += f.safes[i].amountUsd / f.safes[i].capUsd;
    return p;
  }

  function getOwnership(state) {
    const f = ensureFundingState(state).funding;
    const issued = totalShares(f);
    const p = safeFraction(f);
    const full = issued / (1 - p);
    const rows = [{ id: "founder", name: "You", kind: "founder", shares: f.shares.founder }];
    for (let i = 0; i < f.shares.holders.length; i++) {
      const h = f.shares.holders[i];
      rows.push({ id: h.id, name: h.name, kind: "investor", shares: h.shares, investedUsd: h.investedUsd });
    }
    for (let i = 0; i < f.safes.length; i++) {
      const sf = f.safes[i];
      rows.push({ id: sf.id, name: sf.name, kind: "safe", shares: Math.round(full * sf.amountUsd / sf.capUsd), investedUsd: sf.amountUsd, capUsd: sf.capUsd });
    }
    if (f.shares.pool > 0) rows.push({ id: "pool", name: "Employee option pool", kind: "pool", shares: f.shares.pool });
    for (let i = 0; i < rows.length; i++) rows[i].pct = Number(((rows[i].shares / full) * 100).toFixed(2));
    return { rows: rows, founderPct: rows[0].pct, fullyDilutedShares: Math.round(full), board: clone(f.board) };
  }

  function convertSafes(f) {
    const pre = totalShares(f);
    const p = safeFraction(f);
    const full = pre / (1 - p);
    for (let i = 0; i < f.safes.length; i++) {
      const sf = f.safes[i];
      f.shares.holders.push({ id: sf.id, name: sf.name, shares: Math.round(full * sf.amountUsd / sf.capUsd), investedUsd: sf.amountUsd });
    }
    f.safes = [];
  }

  function issuePricedRound(f, holder, amountUsd, preMoneyUsd, poolPct) {
    convertSafes(f);
    const pre = totalShares(f);
    const soldFrac = amountUsd / (preMoneyUsd + amountUsd);
    const post = pre / (1 - soldFrac - poolPct / 100);
    const newShares = Math.round(post * soldFrac);
    f.shares.holders.push({ id: holder.id, name: holder.name, shares: newShares, investedUsd: amountUsd });
    f.shares.pool += Math.round(post * poolPct / 100);
    return { soldPct: Number((soldFrac * 100).toFixed(2)), newShares: newShares, pricePerShare: Number((amountUsd / newShares).toFixed(4)) };
  }

  function mirror(s) {
    const f = s.funding;
    const own = getOwnership(s);
    const ct = s.act2.capTable;
    ct.founderPct = Number(own.founderPct.toFixed(1));
    ct.totalInvestorPct = Number((100 - own.founderPct).toFixed(1));
    ct.totalEquityRaisedUsd = f.raised.equityUsd;
    ct.totalDebtRaisedUsd = f.raised.debtUsd;
    ct.totalRaisedUsd = f.raised.equityUsd + f.raised.debtUsd + f.raised.grantUsd + f.raised.giftUsd;
    if (ct.totalRaisedUsd >= 25000 || s.cash >= 15000) s.act2.act3FactoryLeaseUnlocked = true;
    const others = (s.loans || []).filter(function (l) { return l.managedBy !== "funding"; });
    const mine = f.debts.filter(function (d) { return d.status === "active"; }).map(function (d) {
      return { id: d.id, name: d.name, balance: d.balanceUsd, dailyPayment: d.dailyPaymentUsd, aprPct: d.aprPct, managedBy: "funding" };
    });
    s.loans = others.concat(mine);
  }

  // ---- Gates -----------------------------------------------------------

  function gate(id, label, have, need) {
    return { id: id, label: label, have: have, need: need, met: Number(have) >= Number(need) };
  }

  function buildGates(s, rungId, ctx) {
    const m = ACT2.buildPitchMetrics(s);
    const c = ctx || {};
    const crew = Array.isArray(s.act2.crew) ? s.act2.crew.length : 0;
    const contracts = (s.completedContracts || []).length;
    const stage = Number(s.stage || 1);
    const runRate = typeof c.runRateUsd === "number" ? c.runRateUsd : m.annualizedRunRateUsd;
    if (rungId === "kitchen_table") return [gate("dyno", "Prototype passed the dyno", m.dynoVerified, 1)];
    if (rungId === "pitch_night") return [
      gate("po", "Pilot order signed", m.hasSignedPoOrShipped, 1),
      gate("shipped", "Units shipped", m.unitsShipped, 6),
      gate("crew", "Crew hired", crew + (stage >= 2 ? 1 : 0), 1)
    ];
    if (rungId === "lender_desk") return [
      gate("shipped", "Units shipped", m.unitsShipped, 20),
      gate("contracts", "Orders completed", contracts, 1)
    ];
    if (rungId === "equipment" || rungId === "grant") return [gate("stage", "Machine shop leased", stage, 2)];
    if (rungId === "seed") return [
      gate("stage", "Machine shop running", stage, 2),
      gate("run_rate", "Yearly revenue run rate ($)", runRate, 250000),
      gate("margin", "Gross margin (%)", m.grossMarginPct, 35),
      gate("contracts", "Orders completed", contracts, 2),
      gate("fpy", "First-pass yield (%)", m.fpyPct, 95)
    ];
    return [
      gate("stage", "Tier 1 factory running", stage, 4),
      gate("iatf", "IATF 16949 certified", c.iatfCertified ? 1 : 0, 1),
      gate("customers", "OEM customers", Number(c.oemCustomerCount || 0), 2),
      gate("run_rate", "Yearly revenue run rate ($)", runRate, 3000000)
    ];
  }

  function isClosed(f, rungId) {
    return f.closed.some(function (r) { return r.rungId === rungId; });
  }

  function getLadder(state, ctx) {
    const s = ensureFundingState(state);
    const f = s.funding;
    const day = s.day || 1;
    return RUNGS.map(function (r) {
      const gates = buildGates(s, r.id, ctx);
      const closed = isClosed(f, r.id);
      const gatesMet = gates.every(function (g) { return g.met; });
      const waitDays = Math.max(0, (f.retryDay[r.id] || 0) - day);
      const locked = (r.id === "lender_desk" || r.id === "equipment") && f.debtLockUntilDay > day;
      return {
        id: r.id, step: r.step, name: r.name, place: r.place, backers: r.backers.slice(),
        gates: gates, closed: closed, waitDays: waitDays,
        status: closed ? "closed" : !gatesMet ? "locked" : (waitDays > 0 || locked) ? "waiting" : "open"
      };
    });
  }

  // ---- Meetings: one engine for every rung ------------------------------

  function startMeeting(state, rungId, ctx) {
    const s = ensureFundingState(state);
    const f = s.funding;
    const rung = rungById(rungId);
    if (!rung) return { state: s, ok: false, reason: "Unknown funding rung." };
    const entry = getLadder(s, ctx).find(function (r) { return r.id === rungId; });
    if (entry.status === "closed") return { state: s, ok: false, reason: rung.name + " is already closed." };
    if (entry.status === "locked") {
      const miss = entry.gates.find(function (g) { return !g.met; });
      return { state: s, ok: false, reason: "Not yet: " + miss.label + " (" + miss.have + " of " + miss.need + ").", gates: entry.gates };
    }
    if (entry.status === "waiting") return { state: s, ok: false, reason: "Not available yet. Try again in " + Math.max(entry.waitDays, f.debtLockUntilDay - (s.day || 1)) + " days." };

    const m = ACT2.buildPitchMetrics(s);
    const vouch = rungId === "pitch_night" && isClosed(f, "kitchen_table") && f.trust.uncle_ray >= 80 ? 6 : 0;
    const base = clamp(30 + Math.round(m.readinessScore * 0.25) + vouch, 20, 55);
    const backers = rung.backers.filter(function (id) { return f.burned.indexOf(id) === -1; }).map(function (id) {
      return { id: id, conviction: base, out: false };
    });
    const questions = rung.questions().filter(function (item) { return f.burned.indexOf(item.askerId) === -1; });
    if (backers.length === 0 || questions.length === 0) return { state: s, ok: false, reason: "Nobody in that room will hear you again." };
    f.session = { rungId: rungId, backers: backers, qIndex: 0, total: questions.length, transcript: [], status: "asking", offer: null };
    return { state: s, ok: true, session: f.session, question: questions[0], metrics: m };
  }

  function sessionQuestions(f) {
    return rungById(f.session.rungId).questions().filter(function (item) { return f.burned.indexOf(item.askerId) === -1 || f.session.transcript.some(function (t) { return t.questionId === item.id; }); });
  }

  function answerMeeting(state, choiceIndex) {
    const s = ensureFundingState(state);
    const f = s.funding;
    const sess = f.session;
    if (!sess || sess.status !== "asking") return { state: s, ok: false, reason: "No meeting in progress." };
    const questions = sessionQuestions(f);
    const item = questions[sess.qIndex];
    const opt = item && item.options[choiceIndex];
    if (!opt) return { state: s, ok: false, reason: "Invalid answer." };
    const m = ACT2.buildPitchMetrics(s);

    let delta = opt.delta;
    let reply = opt.reply;
    let verdict = opt.kind === "bluff" ? "bluff" : "honest";
    if (opt.kind === "metric_proof") {
      const pass = Number(m[opt.metricKey] || 0) >= opt.threshold;
      delta = pass ? opt.passDelta : opt.failDelta;
      reply = pass ? opt.passReply : opt.failReply;
      verdict = pass ? "proof" : "proof_failed";
    }
    for (let i = 0; i < sess.backers.length; i++) {
      const b = sess.backers[i];
      const isAsker = b.id === item.askerId || sess.backers.length === 1;
      b.conviction = clamp(b.conviction + (isAsker ? delta : Math.round(delta / 2)), 0, 100);
      if (isAsker && opt.kind === "bluff" && sess.backers.length > 1) {
        b.out = true;
        f.burned.push(b.id);
      }
    }
    sess.transcript.push({ questionId: item.id, askerId: item.askerId, topic: item.topic, chosenLabel: opt.label, verdict: verdict, delta: delta, reply: reply });
    sess.qIndex += 1;
    if (sess.qIndex >= sess.total) resolveMeeting(s, m);
    return { state: s, ok: true, session: sess, lastEntry: sess.transcript[sess.transcript.length - 1], nextQuestion: sess.status === "asking" ? questions[sess.qIndex] : null, metrics: m };
  }

  function leverage(conviction, min) {
    return clamp((conviction - min) / (100 - min), 0, 1);
  }

  function resolveMeeting(s, m) {
    const f = s.funding;
    const sess = f.session;
    const rung = rungById(sess.rungId);
    const day = s.day || 1;
    const lead = sess.backers[0];

    if (rung.id === "pitch_night") {
      const teresa = sess.backers.find(function (b) { return b.id === "teresa_novak"; });
      if (teresa && !teresa.out && teresa.conviction >= YES_CONVICTION) f.lenderRateCutPct = 0.5;
      const yes = sess.backers.filter(function (b) { return BACKERS[b.id].invests && !b.out && b.conviction >= YES_CONVICTION; });
      if (yes.length < 2) return pass(s, PITCH_NIGHT_WAIT_DAYS, yes.length + " said yes. A round needs 2.");
      let sum = 0;
      let total = 0;
      const checks = yes.map(function (b) {
        const usd = roundTo(10000 + leverage(b.conviction, YES_CONVICTION) * 15000, 2500);
        sum += b.conviction;
        total += usd;
        return { backerId: b.id, name: BACKERS[b.id].name, amountUsd: usd };
      });
      const capUsd = roundTo(1500000 + leverage(sum / yes.length, YES_CONVICTION) * 1000000, 100000);
      return offer(sess, { kind: "safe", amountUsd: total, capUsd: capUsd, soldPct: Number((total / capUsd * 100).toFixed(2)), checks: checks });
    }

    if (lead.conviction < rung.minConviction) return pass(s, rung.id === "kitchen_table" ? 7 : 30, BACKERS[lead.id].name + " said no.");
    const lev = leverage(lead.conviction, rung.minConviction);

    if (rung.id === "kitchen_table") return offer(sess, { kind: "choice", options: [
      { id: "gift", kind: "gift", amountUsd: 5000 },
      { id: "note", kind: "family_note", amountUsd: 12000, aprPct: 5, termDays: 730 }
    ] });
    if (rung.id === "lender_desk") {
      const maxUsd = roundTo(clamp(m.trailing30dRevenueUsd * 4, 10000, 50000), 5000);
      return offer(sess, { kind: "microloan", minUsd: 10000, maxUsd: maxUsd, aprPct: Number((9.5 - f.lenderRateCutPct - lev * 0.5).toFixed(2)), termDays: 2190, ownMoneyPct: 10, personalGuarantee: true });
    }
    if (rung.id === "equipment") return offer(sess, { kind: "equipment", priceUsd: 65000, downPct: 10, aprPct: Number((9.5 - lev).toFixed(2)), termDays: 1825, lien: "machining_center" });
    if (rung.id === "grant") return offer(sess, { kind: "grant", reimbursePct: 50, capUsd: 25000, reportWithinDays: 30, payoutAfterDays: 30 });
    if (rung.id === "seed") {
      const preUsd = roundTo(4000000 + lev * 1600000, 100000);
      return offer(sess, { kind: "priced", amountUsd: 1200000, preMoneyUsd: preUsd, soldPct: Number((1200000 / (preUsd + 1200000) * 100).toFixed(2)), poolPct: 10, boardSeats: { investor: 1, independent: 0 }, liquidationPreference: "1x non-participating", reportEveryDays: REPORT_EVERY_DAYS });
    }
    const preA = roundTo(28000000 + lev * 8000000, 500000);
    return offer(sess, { kind: "priced", amountUsd: 8000000, preMoneyUsd: preA, soldPct: Number((8000000 / (preA + 8000000) * 100).toFixed(2)), poolPct: 0, boardSeats: { investor: 2, independent: 1 }, liquidationPreference: "1x non-participating", reportEveryDays: REPORT_EVERY_DAYS, boardVoteOverUsd: BOARD_VOTE_MIN_USD });
  }

  function offer(sess, terms) {
    sess.status = "offer";
    sess.offer = terms;
  }

  function pass(s, waitDays, note) {
    const sess = s.funding.session;
    sess.status = "passed";
    sess.note = note;
    s.funding.retryDay[sess.rungId] = (s.day || 1) + waitDays;
    addLog(s, rungById(sess.rungId).name + ": " + note);
  }

  function leaveMeeting(state) {
    const s = ensureFundingState(state);
    const sess = s.funding.session;
    if (sess && sess.rungId === "pitch_night" && sess.status !== "passed") {
      s.funding.retryDay.pitch_night = (s.day || 1) + PITCH_NIGHT_WAIT_DAYS;
    }
    s.funding.session = null;
    return { state: s, ok: true };
  }

  // ---- Closing ---------------------------------------------------------

  function dailyPayment(principal, aprPct, termDays) {
    const r = aprPct / 100 / 365;
    return money(principal * r / (1 - Math.pow(1 + r, -termDays)));
  }

  function cashIn(s, usd) {
    s.cash = money(s.cash + usd);
    if (s.funding.covenantWindow) s.funding.covenantWindow.financingInUsd += usd;
  }

  function addDebt(s, d) {
    const debt = {
      id: d.id, name: d.name, kind: d.kind, principalUsd: d.principalUsd, balanceUsd: d.principalUsd, aprPct: d.aprPct,
      dailyPaymentUsd: d.termDays ? dailyPayment(d.principalUsd, d.aprPct, d.termDays) : 0,
      startDay: s.day || 1, missedDays: 0, interestPaidUsd: 0, status: "active",
      personalGuarantee: !!d.personalGuarantee, lien: d.lien || null, contractId: d.contractId || null, covenant: d.covenant || null
    };
    s.funding.debts.push(debt);
    s.funding.raised.debtUsd += d.principalUsd;
    cashIn(s, d.principalUsd);
    return debt;
  }

  function acceptOffer(state, choice) {
    const s = ensureFundingState(state);
    const f = s.funding;
    const sess = f.session;
    if (!sess || sess.status !== "offer") return { state: s, ok: false, reason: "No offer on the table." };
    const pick = choice || {};
    const day = s.day || 1;
    let o = sess.offer;
    if (o.kind === "choice") {
      o = o.options.find(function (x) { return x.id === pick.optionId; });
      if (!o) return { state: s, ok: false, reason: "Pick the gift or the note." };
    }
    let amountUsd = o.amountUsd || 0;
    let detail = null;

    if (o.kind === "gift") {
      cashIn(s, amountUsd);
      f.raised.giftUsd += amountUsd;
    } else if (o.kind === "family_note") {
      detail = addDebt(s, { id: "family_note", name: "Family note (Ray Kowalski)", kind: "family_note", principalUsd: amountUsd, aprPct: o.aprPct, termDays: o.termDays });
    } else if (o.kind === "safe") {
      for (let i = 0; i < o.checks.length; i++) {
        f.safes.push({ id: o.checks[i].backerId, name: o.checks[i].name, amountUsd: o.checks[i].amountUsd, capUsd: o.capUsd });
      }
      cashIn(s, amountUsd);
      f.raised.equityUsd += amountUsd;
    } else if (o.kind === "microloan") {
      amountUsd = roundTo(clamp(Number(pick.amountUsd || o.maxUsd), o.minUsd, o.maxUsd), 5000);
      if (s.cash < amountUsd * o.ownMoneyPct / 100) return { state: s, ok: false, reason: "You need $" + (amountUsd * o.ownMoneyPct / 100).toLocaleString("en-US") + " of your own cash in the business (" + o.ownMoneyPct + "%)." };
      detail = addDebt(s, { id: "microloan", name: "SBA-backed microloan", kind: "microloan", principalUsd: amountUsd, aprPct: o.aprPct, termDays: o.termDays, personalGuarantee: true });
    } else if (o.kind === "equipment") {
      const down = o.priceUsd * o.downPct / 100;
      if (s.cash < down) return { state: s, ok: false, reason: "You need $" + down.toLocaleString("en-US") + " for the down payment." };
      amountUsd = o.priceUsd - down;
      detail = addDebt(s, { id: "equipment_loan", name: "Machining center loan", kind: "equipment", principalUsd: amountUsd, aprPct: o.aprPct, termDays: o.termDays, lien: o.lien });
      if (f.grant && f.grant.status === "awarded") f.grant.spendUsd += o.priceUsd;
    } else if (o.kind === "grant") {
      f.grant = { status: "awarded", awardedDay: day, reimbursePct: o.reimbursePct, capUsd: o.capUsd, spendUsd: 0, reportWithinDays: o.reportWithinDays, payoutAfterDays: o.payoutAfterDays, reportDueDay: 0, payoutDay: 0, paidUsd: 0 };
    } else if (o.kind === "priced") {
      const lead = BACKERS[sess.backers[0].id];
      detail = issuePricedRound(f, { id: sess.backers[0].id, name: lead.name }, amountUsd, o.preMoneyUsd, o.poolPct);
      f.board.investor = o.boardSeats.investor;
      f.board.independent = o.boardSeats.independent;
      f.reporting.nextDueDay = day + o.reportEveryDays;
      cashIn(s, amountUsd);
      f.raised.equityUsd += amountUsd;
    }

    f.closed.push({ rungId: sess.rungId, day: day, kind: o.kind, amountUsd: amountUsd, terms: clone(o) });
    sess.status = "closed";
    mirror(s);
    addLog(s, rungById(sess.rungId).name + " closed: " + o.kind.replace("_", " ") + (amountUsd ? " $" + amountUsd.toLocaleString("en-US") : "") + ". You own " + getOwnership(s).founderPct + "%.");
    return { state: s, ok: true, closed: f.closed[f.closed.length - 1], detail: detail, ownership: getOwnership(s) };
  }

  // Bank term loan with a coverage covenant. Opens after the seed round.
  function takeTermLoan(state, amountUsd) {
    const s = ensureFundingState(state);
    const f = s.funding;
    const day = s.day || 1;
    if (!isClosed(f, "seed")) return { state: s, ok: false, reason: "The bank wants to see an institutional investor first." };
    if (f.debtLockUntilDay > day) return { state: s, ok: false, reason: "Lenders will not talk to you for " + (f.debtLockUntilDay - day) + " more days." };
    if (f.debts.some(function (d) { return d.kind === "term_loan" && d.status === "active"; })) return { state: s, ok: false, reason: "You already have a term loan." };
    const usd = roundTo(clamp(Number(amountUsd || 350000), 100000, 350000), 25000);
    const debt = addDebt(s, { id: "term_loan", name: "SBA-backed term loan", kind: "term_loan", principalUsd: usd, aprPct: 9.75, termDays: 3650, personalGuarantee: true,
      covenant: { minDscr: COVENANT_MIN_DSCR, nextTestDay: day + COVENANT_TEST_DAYS, breaches: 0, lastDscr: null } });
    f.covenantWindow = { startCash: s.cash, financingInUsd: 0, debtServiceUsd: 0, capexUsd: 0 };
    mirror(s);
    addLog(s, "Term loan closed: $" + usd.toLocaleString("en-US") + " at 9.75%. Covenant: cash flow at least 1.25x debt payments.");
    return { state: s, ok: true, debt: debt };
  }

  // Advance against the active purchase order. Repaid when that order is done.
  function takePoAdvance(state) {
    const s = ensureFundingState(state);
    const f = s.funding;
    const c = s.activeContract;
    if (!isClosed(f, "lender_desk")) return { state: s, ok: false, reason: "Open an account at the lender's desk first." };
    if (!c) return { state: s, ok: false, reason: "No open purchase order to borrow against." };
    if (f.debts.some(function (d) { return d.kind === "po_advance" && d.status === "active"; })) return { state: s, ok: false, reason: "An advance is already open." };
    const left = Math.max(0, c.qty - c.shipped);
    const usd = Math.floor(left * SIM.getKitUnitCost(s, Math.max(1, left)) * 0.8);
    if (usd < 500) return { state: s, ok: false, reason: "The order is too small to advance against." };
    const debt = addDebt(s, { id: "po_advance", name: "Purchase-order advance", kind: "po_advance", principalUsd: usd, aprPct: 36.5, termDays: 0, contractId: c.id });
    mirror(s);
    return { state: s, ok: true, debt: debt };
  }

  function fileGrantReport(state) {
    const s = ensureFundingState(state);
    const g = s.funding.grant;
    if (!g || g.status !== "awarded" || g.spendUsd <= 0) return { state: s, ok: false, reason: "Nothing to report yet. Buy the equipment first." };
    g.status = "reported";
    g.payoutDay = (s.day || 1) + g.payoutAfterDays;
    return { state: s, ok: true, expectedUsd: Math.min(g.capUsd, g.spendUsd * g.reimbursePct / 100) };
  }

  function fileInvestorReport(state) {
    const s = ensureFundingState(state);
    const r = s.funding.reporting;
    if (!r.nextDueDay) return { state: s, ok: false, reason: "No investors to report to yet." };
    r.nextDueDay = (s.day || 1) + REPORT_EVERY_DAYS;
    return { state: s, ok: true, nextDueDay: r.nextDueDay };
  }

  function noteCapex(state, usd) {
    const s = ensureFundingState(state);
    if (s.funding.covenantWindow) s.funding.covenantWindow.capexUsd += Number(usd || 0);
    return s;
  }

  // ---- Daily tick: interest, payments, defaults, covenants, grant ---------

  function tickDay(state, ctx) {
    const s = ensureFundingState(state);
    const f = s.funding;
    const day = s.day || 1;
    const events = [];
    const win = f.covenantWindow;

    for (let i = 0; i < f.debts.length; i++) {
      const d = f.debts[i];
      if (d.status !== "active") continue;
      const interest = money(d.balanceUsd * d.aprPct / 100 / 365);

      if (d.kind === "po_advance") {
        d.balanceUsd = money(d.balanceUsd + interest);
        if (!s.activeContract || s.activeContract.id !== d.contractId) {
          const paid = Math.min(Math.max(0, s.cash), d.balanceUsd);
          s.cash = money(s.cash - paid);
          d.balanceUsd = money(d.balanceUsd - paid);
          if (d.balanceUsd <= 0.01) { d.status = "paid"; events.push({ type: "paid_off", debtId: d.id }); }
        }
        continue;
      }

      const due = Math.min(d.dailyPaymentUsd, money(d.balanceUsd + interest));
      if (s.cash >= due) {
        s.cash = money(s.cash - due);
        d.balanceUsd = money(d.balanceUsd + interest - due);
        d.interestPaidUsd = money(d.interestPaidUsd + interest);
        d.missedDays = 0;
        if (win) win.debtServiceUsd += due;
        if (d.balanceUsd <= 0.01) { d.balanceUsd = 0; d.status = "paid"; events.push({ type: "paid_off", debtId: d.id }); }
        continue;
      }

      d.balanceUsd = money(d.balanceUsd + interest);
      d.missedDays += 1;
      events.push({ type: "missed_payment", debtId: d.id, missedDays: d.missedDays });
      if (d.kind === "family_note") {
        f.trust.uncle_ray = Math.max(0, f.trust.uncle_ray - 5);
      } else if (d.missedDays >= DEFAULT_MISSED_DAYS) {
        defaultDebt(s, d, events);
      }
    }

    const loan = f.debts.find(function (d) { return d.status === "active" && d.covenant; });
    if (loan && win && day >= loan.covenant.nextTestDay) {
      const operating = (s.cash - win.startCash) - win.financingInUsd + win.debtServiceUsd + win.capexUsd;
      const dscr = win.debtServiceUsd > 0 ? Number((operating / win.debtServiceUsd).toFixed(2)) : 99;
      loan.covenant.lastDscr = dscr;
      loan.covenant.nextTestDay = day + COVENANT_TEST_DAYS;
      if (dscr < loan.covenant.minDscr) {
        loan.covenant.breaches += 1;
        if (loan.covenant.breaches >= 2) {
          events.push({ type: "loan_called", debtId: loan.id, dscr: dscr });
          addLog(s, "The bank called your term loan after a second covenant miss (coverage " + dscr + "x).");
          defaultDebt(s, loan, events);
        } else {
          const fee = money(loan.balanceUsd * 0.01);
          s.cash = money(s.cash - fee);
          loan.aprPct = Number((loan.aprPct + 1).toFixed(2));
          events.push({ type: "covenant_waiver", debtId: loan.id, dscr: dscr, feeUsd: fee, aprPct: loan.aprPct });
          addLog(s, "Covenant missed (coverage " + dscr + "x, need 1.25x). Waiver fee $" + fee.toLocaleString("en-US") + ", rate now " + loan.aprPct + "%.");
        }
      } else {
        events.push({ type: "covenant_ok", debtId: loan.id, dscr: dscr });
      }
      f.covenantWindow = { startCash: s.cash, financingInUsd: 0, debtServiceUsd: 0, capexUsd: 0 };
    }

    const g = f.grant;
    if (g && g.status === "awarded" && g.spendUsd > 0 && !g.reportDueDay) g.reportDueDay = day + g.reportWithinDays;
    if (g && g.status === "awarded" && g.reportDueDay && day > g.reportDueDay) {
      g.status = "forfeited";
      events.push({ type: "grant_forfeited" });
      addLog(s, "Grant canceled: the spending report was not filed in time.");
    }
    if (g && g.status === "reported" && day >= g.payoutDay) {
      g.paidUsd = Math.min(g.capUsd, g.spendUsd * g.reimbursePct / 100);
      g.status = "paid";
      cashIn(s, g.paidUsd);
      f.raised.grantUsd += g.paidUsd;
      events.push({ type: "grant_paid", amountUsd: g.paidUsd });
      addLog(s, "Grant reimbursement received: $" + g.paidUsd.toLocaleString("en-US") + ".");
    }

    const r = f.reporting;
    if (r.nextDueDay && day > r.nextDueDay) {
      r.missed += 1;
      r.nextDueDay = day + REPORT_EVERY_DAYS;
      events.push({ type: "report_missed", missed: r.missed });
    }

    mirror(s);
    return { state: s, ok: true, events: events };
  }

  function defaultDebt(s, d, events) {
    const f = s.funding;
    if (d.lien) {
      d.status = "repossessed";
      d.balanceUsd = 0;
      f.repossessed.push(d.lien);
      events.push({ type: "repossessed", debtId: d.id, asset: d.lien });
      addLog(s, "Kessel Machine Tool repossessed the machining center.");
    } else {
      const taken = Math.min(Math.max(0, s.cash), d.balanceUsd);
      s.cash = money(s.cash - taken);
      d.balanceUsd = money(d.balanceUsd - taken);
      d.missedDays = 0;
      if (d.balanceUsd <= 0.01) d.status = "paid";
      events.push({ type: "guarantee_called", debtId: d.id, takenUsd: taken });
      addLog(s, "Default on " + d.name + ": the lender took $" + taken.toLocaleString("en-US") + " under your personal guarantee.");
    }
    f.debtLockUntilDay = (s.day || 1) + DEBT_LOCK_DAYS;
    s.reputation = Math.max(0, (s.reputation || 10) - 20);
  }

  // ---- Board ----------------------------------------------------------

  function getBoardConfidence(state, ctx) {
    const s = ensureFundingState(state);
    const f = s.funding;
    const m = ACT2.buildPitchMetrics(s);
    const c = ctx || {};
    const onTime = typeof c.onTimePct === "number" ? c.onTimePct : m.onTimeDeliveryPct;
    const loan = f.debts.find(function (d) { return d.covenant; });
    let score = 50;
    score += onTime >= 95 ? 15 : -15;
    score += m.grossMarginPct >= 35 ? 15 : -15;
    score -= f.reporting.missed * 10;
    score -= loan ? loan.covenant.breaches * 20 : 0;
    return clamp(score, 0, 100);
  }

  function boardVote(state, usd, ctx) {
    const s = ensureFundingState(state);
    const b = s.funding.board;
    const needed = b.investor >= 2 && Number(usd) >= BOARD_VOTE_MIN_USD;
    const confidence = getBoardConfidence(s, ctx);
    return { needed: needed, approved: !needed || confidence >= 50, confidence: confidence };
  }

  function getCapacityMultiplier(state) {
    const f = state.funding;
    return f && f.repossessed.indexOf("machining_center") !== -1 ? 0.5 : 1;
  }

  return {
    BACKERS, RUNGS, FOUNDER_SHARES, YES_CONVICTION, DEFAULT_MISSED_DAYS, COVENANT_MIN_DSCR, BOARD_VOTE_MIN_USD,
    ensureFundingState, getLadder, getOwnership,
    startMeeting, answerMeeting, acceptOffer, leaveMeeting,
    takeTermLoan, takePoAdvance, fileGrantReport, fileInvestorReport, noteCapex,
    tickDay, getBoardConfidence, boardVote, getCapacityMultiplier
  };
});
