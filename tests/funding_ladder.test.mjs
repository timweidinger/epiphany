import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sim = require("../sim.js");
const act2 = require("../act2_hustle.js");
const F = require("../funding.js");

function postPilot() {
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  s = sim.completeDynoNow(s).state;
  s = sim.packAndShipPrototype(s).state;
  s = sim.sleepAndWake(s).state;
  s = sim.answerPhone(s).state;
  return sim.acceptPilotPO(s).state;
}

function withTraction(opts) {
  let s = act2.depotPool(postPilot(), 101).state;
  s = act2.negotiateWorker(s, "hector_v", 25).state;
  s.totalShipped = opts.shipped;
  s.totalBuilt = opts.shipped;
  s.stage = opts.stage || 1;
  s.cash = opts.cash === undefined ? 20000 : opts.cash;
  s.completedContracts = (opts.contracts || []).slice();
  return s;
}

// Answer every question with the same option index (0 proof, 1 honest, 2 bluff).
function runMeeting(s, rungId, pick, ctx) {
  let res = F.startMeeting(s, rungId, ctx);
  assert.equal(res.ok, true, res.reason);
  while (res.session.status === "asking") {
    const i = typeof pick === "function" ? pick(res.session.qIndex) : pick;
    res = F.answerMeeting(res.state, i);
  }
  return res;
}

function tick(s, days) {
  const events = [];
  for (let i = 0; i < days; i++) {
    s.day += 1;
    const res = F.tickDay(s);
    s = res.state;
    events.push(...res.events);
  }
  return { state: s, events };
}

const seedCtx = { runRateUsd: 400000 };
const seriesACtx = { runRateUsd: 4000000, iatfCertified: true, oemCustomerCount: 2 };

test("the ladder opens rung by rung and the boardroom must be earned", () => {
  const s = postPilot();
  const status = Object.fromEntries(F.getLadder(s).map((r) => [r.id, r.status]));
  assert.equal(status.kitchen_table, "open");
  assert.equal(status.pitch_night, "locked");
  assert.equal(status.series_a, "locked");

  const blocked = F.startMeeting(s, "series_a");
  assert.equal(blocked.ok, false);
  assert.match(blocked.reason, /Tier 1 factory running/);

  const early = F.startMeeting(s, "pitch_night");
  assert.equal(early.ok, false);
  assert.match(early.reason, /Units shipped \(0 of 6\)/);
});

test("kitchen table: a gift has no strings, a family note has payments and costs trust when missed", () => {
  const gift = F.acceptOffer(runMeeting(postPilot(), "kitchen_table", 1).state, { optionId: "gift" });
  assert.equal(gift.state.cash, 2400 + 5000);
  assert.equal(gift.state.funding.debts.length, 0);

  let res = F.acceptOffer(runMeeting(postPilot(), "kitchen_table", 1).state, { optionId: "note" });
  let s = res.state;
  assert.equal(s.cash, 2400 + 12000);
  const pay = res.detail.dailyPaymentUsd;
  assert.ok(pay > 12000 / 730 && pay < 18, "payment covers principal plus 5% interest: " + pay);
  assert.equal(s.loans.filter((l) => l.managedBy === "funding").length, 1);

  // The sim's own day tick must not charge a loan that funding.js manages.
  const before = s.loans[0].balance;
  const simDay = sim.advanceManufacturingDay(Object.assign({}, s, { phase: "manufacturing" }));
  assert.equal(simDay.state.loans.find((l) => l.managedBy === "funding").balance, before);

  s.cash = 0;
  const late = tick(s, 3);
  assert.equal(late.events.filter((e) => e.type === "missed_payment").length, 3);
  assert.equal(late.state.funding.trust.uncle_ray, 85);
  assert.ok(late.state.funding.debts[0].balanceUsd > 12000, "unpaid interest is added to the balance");

  s.cash = 50000;
  const done = tick(s, 730);
  assert.equal(done.state.funding.debts[0].status, "paid");
  const paid = 50000 - done.state.cash;
  assert.ok(paid > 12600 && paid < 12700, "total repaid on $12,000 at 5% over two years: " + paid);
});

test("pitch night: each local backer decides alone and the SAFE sells amount divided by cap", () => {
  const res = runMeeting(withTraction({ shipped: 12 }), "pitch_night", 0);
  assert.equal(res.session.status, "offer");
  const o = res.session.offer;
  assert.equal(o.kind, "safe");
  assert.equal(o.checks.length, 4, "the loan officer asks a question but does not invest");
  for (const c of o.checks) assert.ok(c.amountUsd >= 10000 && c.amountUsd <= 25000);
  assert.ok(o.capUsd >= 1500000 && o.capUsd <= 2500000);
  assert.ok(o.amountUsd >= 20000 && o.amountUsd <= 100000);

  const closed = F.acceptOffer(res.state);
  assert.equal(closed.state.cash, 20000 + o.amountUsd);
  const own = closed.ownership;
  assert.ok(Math.abs(own.founderPct - (100 - (o.amountUsd / o.capUsd) * 100)) < 0.02);
  assert.equal(own.rows.filter((r) => r.kind === "safe").length, 4);
  assert.equal(closed.state.funding.lenderRateCutPct, 0.5, "impressing the loan officer cuts the later loan rate");
  assert.equal(closed.state.act2.capTable.founderPct, Number(own.founderPct.toFixed(1)));
});

test("pitch night: a caught bluff loses that backer for good and a failed night means a 14 day wait", () => {
  const s0 = withTraction({ shipped: 12 });
  const res = runMeeting(s0, "pitch_night", 2);
  assert.equal(res.session.status, "passed");
  assert.deepEqual(res.state.funding.burned.sort(), ["denise_okafor", "priya_raman", "sal_moretti", "teresa_novak", "walt_brenner"]);
  assert.equal(res.state.funding.retryDay.pitch_night, s0.day + 14);
  assert.equal(F.startMeeting(F.leaveMeeting(res.state).state, "pitch_night").ok, false);

  // One bluff to Walt: he is out, the other three can still fund the round.
  const mixed = runMeeting(s0, "pitch_night", (i) => (i === 0 ? 2 : 0));
  assert.equal(mixed.session.status, "offer");
  assert.ok(!mixed.session.offer.checks.some((c) => c.backerId === "walt_brenner"));
  assert.equal(mixed.session.offer.checks.length, 3);
});

test("ownership: the SAFE converts at the seed round, the pool and each round dilute everyone", () => {
  let s = F.acceptOffer(runMeeting(withTraction({ shipped: 12 }), "pitch_night", 0).state).state;
  const safePct = 100 - F.getOwnership(s).founderPct;

  s.stage = 2;
  s.completedContracts = ["meridian_pilot_12", "second_order"];
  const seedMeet = runMeeting(s, "seed", 1, seedCtx);
  const seed = seedMeet.session.offer;
  assert.equal(seed.kind, "priced");
  assert.ok(seed.preMoneyUsd >= 4000000 && seed.preMoneyUsd <= 5600000);
  s = F.acceptOffer(seedMeet.state).state;

  let own = F.getOwnership(s);
  const keep = 1 - seed.soldPct / 100 - 0.10;
  assert.ok(Math.abs(own.founderPct - (100 - safePct) * keep) < 0.05, "founder " + own.founderPct);
  assert.equal(own.rows.filter((r) => r.kind === "safe").length, 0, "SAFEs became shares");
  assert.ok(Math.abs(own.rows.find((r) => r.id === "naomi_castellanos").pct - seed.soldPct) < 0.05);
  assert.ok(Math.abs(own.rows.find((r) => r.id === "pool").pct - 10) < 0.05);
  assert.ok(Math.abs(own.rows.reduce((t, r) => t + r.pct, 0) - 100) < 0.1);
  assert.deepEqual(own.board, { founder: 2, investor: 1, independent: 0 });

  s.stage = 4;
  const aMeet = runMeeting(s, "series_a", 1, seriesACtx);
  const a = aMeet.session.offer;
  assert.ok(a.preMoneyUsd >= 28000000 && a.preMoneyUsd <= 36000000);
  const founderBefore = own.founderPct;
  s = F.acceptOffer(aMeet.state).state;
  own = F.getOwnership(s);
  assert.ok(Math.abs(own.founderPct - founderBefore * (1 - a.soldPct / 100)) < 0.05);
  assert.ok(own.founderPct > 45 && own.founderPct < 60, "founder after Series A: " + own.founderPct);
  assert.deepEqual(own.board, { founder: 2, investor: 2, independent: 1 });
});

test("lender's desk: own-money rule, a personal guarantee, and default after 10 missed days", () => {
  const s0 = withTraction({ shipped: 90, contracts: ["meridian_pilot_12"], cash: 2000 });
  const meet = runMeeting(s0, "lender_desk", 1);
  const o = meet.session.offer;
  assert.equal(o.kind, "microloan");
  assert.equal(o.maxUsd, 50000);
  assert.ok(o.aprPct >= 8 && o.aprPct <= 13);

  const poor = F.acceptOffer(meet.state, { amountUsd: 50000 });
  assert.equal(poor.ok, false);
  assert.match(poor.reason, /\$5,000 of your own cash/);

  let s = F.acceptOffer(meet.state, { amountUsd: 20000 }).state;
  assert.equal(s.cash, 22000);
  s.cash = 3000.5;
  s.funding.debts[0].dailyPaymentUsd = 99999;
  const out = tick(s, F.DEFAULT_MISSED_DAYS);
  const call = out.events.find((e) => e.type === "guarantee_called");
  assert.equal(call.takenUsd, 3000.5);
  assert.equal(out.state.cash, 0);
  assert.ok(out.state.funding.debtLockUntilDay > out.state.day);
});

test("machines and grants: a lien takes the machine, the grant pays half back only after a report", () => {
  const base = withTraction({ shipped: 30, stage: 2, cash: 30000 });
  let s = F.acceptOffer(runMeeting(base, "grant", 1).state).state;
  assert.equal(s.cash, 30000, "a grant award pays nothing up front");
  assert.equal(F.fileGrantReport(s).ok, false);

  const eq = runMeeting(s, "equipment", 1);
  s = F.acceptOffer(eq.state).state;
  assert.equal(s.funding.debts[0].principalUsd, 58500);
  assert.equal(s.funding.grant.spendUsd, 65000);

  const reported = F.fileGrantReport(s);
  assert.equal(reported.expectedUsd, 25000);
  const paid = tick(reported.state, 30);
  assert.equal(paid.events.filter((e) => e.type === "grant_paid")[0].amountUsd, 25000);

  // Same purchase, no report: the award is canceled.
  const silent = tick(s, 32);
  assert.equal(silent.state.funding.grant.status, "forfeited");
  assert.equal(silent.events.filter((e) => e.type === "grant_paid").length, 0);

  // Stop paying for the machine: it is repossessed and capacity halves.
  s.cash = 0;
  const repo = tick(s, F.DEFAULT_MISSED_DAYS);
  assert.ok(repo.events.some((e) => e.type === "repossessed"));
  assert.equal(F.getCapacityMultiplier(repo.state), 0.5);
  assert.equal(F.getCapacityMultiplier(base), 1);
});

test("term loan covenant: one miss costs a fee and a higher rate, a second miss calls the loan", () => {
  let s = withTraction({ shipped: 30, stage: 2, contracts: ["a", "b"], cash: 20000 });
  assert.equal(F.takeTermLoan(s, 300000).ok, false, "needs the seed round first");
  s = F.acceptOffer(runMeeting(s, "seed", 1, seedCtx).state).state;
  s = F.takeTermLoan(s, 300000).state;
  const loan = () => s.funding.debts.find((d) => d.kind === "term_loan");
  assert.equal(loan().aprPct, 9.75);

  // Cash only falls by the payments: operating cash flow is zero, coverage is 0x.
  let out = tick(s, 90);
  s = out.state;
  const waiver = out.events.find((e) => e.type === "covenant_waiver");
  assert.ok(waiver && waiver.dscr < F.COVENANT_MIN_DSCR && waiver.feeUsd > 2900);
  assert.equal(loan().aprPct, 10.75);

  // A healthy quarter passes: earn twice the debt service.
  for (let i = 0; i < 90; i++) { s.cash += loan().dailyPaymentUsd * 2; s = tick(s, 1).state; }
  assert.equal(loan().covenant.breaches, 1);
  assert.ok(loan().covenant.lastDscr >= 1.9);

  out = tick(s, 90);
  assert.ok(out.events.some((e) => e.type === "loan_called"));
  assert.ok(out.state.funding.debtLockUntilDay > out.state.day);
});

test("board: after the Series A, moves of $1M or more need a vote that follows performance", () => {
  let s = withTraction({ shipped: 30, stage: 4, contracts: ["a", "b"], cash: 20000 });
  assert.equal(F.boardVote(s, 5000000).needed, false, "a founder-only board needs no vote");
  s = F.acceptOffer(runMeeting(s, "series_a", 1, seriesACtx).state).state;
  assert.equal(F.boardVote(s, 500000).needed, false);

  const good = F.boardVote(s, 1650000, { onTimePct: 98 });
  assert.equal(good.needed, true);
  assert.equal(good.approved, true);

  s.funding.reporting.missed = 2;
  const bad = F.boardVote(s, 1650000, { onTimePct: 80 });
  assert.equal(bad.approved, false);
  assert.ok(bad.confidence < 50);
});

test("old saves: rounds closed under the old investor ids keep their money and their stake", () => {
  let s = withTraction({ shipped: 12 });
  s.act2.closedRounds = [{ investorId: "great_lakes_angels", name: "Great Lakes Hardware Angels", checkSize: 150000, equityPct: 13, closedDay: 9 }];
  s = F.ensureFundingState(s);
  assert.ok(Math.abs(F.getOwnership(s).founderPct - 87) < 0.05);
  assert.equal(F.getLadder(s).find((r) => r.id === "pitch_night").status, "closed");
});
