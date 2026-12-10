/* Epiphany Act 2: Garage Hustle, Home Depot Day-Labor Crew & Startup Fundraising Engine */
(function (root, factory) {
  const simRef = (typeof module === "object" && module.exports)
    ? require("./sim.js")
    : root.EPIPHANY_SIM;
  const api = factory(simRef);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_ACT2 = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (SIM) {
  "use strict";

  const MAX_GARAGE_STATIONS = 4;
  const SHIFT_HOURS = 8;
  const PROJECTED_CNC_COGS_USD = 21;
  const CONVICTION_TERM_SHEET_MIN = 65;

  const GARAGE_STATIONS = [
    {
      id: "prep_deburr",
      name: "Prep & Deburr Table",
      shortName: "Prep & Deburr",
      role: "Cleans raw 6061-T6 aluminum housings, checks bores, and stages 20-part kits.",
      bonusSummary: "+25% crew line throughput, -1.8% burr scrap",
      positionHint: "East Bay Front"
    },
    {
      id: "manual_assembly",
      name: "Manual Sub-Assembly Bench",
      shortName: "Manual Assembly",
      role: "Installs 82C wax cores, springs, EPDM O-rings, and hand-torques M6 bolts to 12.0 Nm.",
      bonusSummary: "Primary unit build output (+100% build speed)",
      positionHint: "Center Folding Line"
    },
    {
      id: "leak_dyno_qc",
      name: "Benchtop Leak & Dyno Check",
      shortName: "Leak & Dyno QC",
      role: "Pressure-tests every valve at 2.0 bar before shipping to Meridian Auto to prevent chargebacks.",
      bonusSummary: "Catches 80% of seal defects pre-ship, +0.16 CpK",
      positionHint: "Bench Side Rig"
    },
    {
      id: "pack_ship",
      name: "Packing & Shipping Table",
      shortName: "Pack & Ship",
      role: "Seats tested units in charcoal foam, prints serialized slips, and stacks UPS/freight boxes.",
      bonusSummary: "+30% finished throughput (2x packing speed with Big Ray)",
      positionHint: "Garage Door Bay"
    }
  ];

  const DAY_LABOR_ROSTER = [
    {
      id: "carlos_m",
      name: "Carlos M.",
      archetype: "Retired Detroit Tool-and-Die Helper",
      baseWage: 28,
      unitsPerHour: 2.6,
      qualityPct: 98.5,
      reliabilityPct: 96,
      preferredStation: "manual_assembly",
      negotiationStyle: "firm",
      minAcceptRatio: 0.93,
      walkOffRatio: 0.85,
      traits: ["98.5% Precision", "Ultra-Reliable", "Slow Negotiator"],
      bio: "31 years around Detroit die shops. Never strips an M6 aluminum thread and checks every O-ring twice.",
      specialPerk: "torque_master",
      shirtColor: 0x3a526e,
      hatColor: 0xd99b43
    },
    {
      id: "devon_r",
      name: "Devon R.",
      archetype: "Community-College Auto Tech",
      baseWage: 22,
      unitsPerHour: 3.1,
      qualityPct: 94.0,
      reliabilityPct: 88,
      preferredStation: "manual_assembly",
      negotiationStyle: "flexible",
      minAcceptRatio: 0.86,
      walkOffRatio: 0.76,
      traits: ["Fast 3.1 u/hr", "Hustler", "W-2 Potential"],
      bio: "Shows up in steel-toe boots between morning engine labs. Fast hands on subassemblies and hungry to learn.",
      specialPerk: "fast_hands",
      shirtColor: 0x2f6b55,
      hatColor: 0x222933
    },
    {
      id: "hector_v",
      name: "Hector V.",
      archetype: "Contractor Carpenter & Assembler",
      baseWage: 24,
      unitsPerHour: 2.8,
      qualityPct: 95.0,
      reliabilityPct: 92,
      preferredStation: "prep_deburr",
      negotiationStyle: "steady",
      minAcceptRatio: 0.88,
      walkOffRatio: 0.79,
      traits: ["Table Setup Pro", "Clean Deburr", "Steady Hands"],
      bio: "Brings his own folding sawhorses and deburring knives. Keeps kit trays spotless and assembly tables moving.",
      specialPerk: "table_organizer",
      shirtColor: 0x7c4f2b,
      hatColor: 0xc28a3d
    },
    {
      id: "toby_k",
      name: "Toby K.",
      archetype: "Eager Kid on the Curb",
      baseWage: 15,
      unitsPerHour: 2.2,
      qualityPct: 84.0,
      reliabilityPct: 72,
      preferredStation: "prep_deburr",
      negotiationStyle: "eager",
      minAcceptRatio: 0.78,
      walkOffRatio: 0.65,
      traits: ["Cheap $15/hr", "High Scrap Unsupervised", "Flight Risk"],
      bio: "Needs cash by 5 PM and will take almost any rate, but over-torques aluminum bosses unless a QC tester checks his work.",
      specialPerk: "cheap_risky",
      shirtColor: 0x8f3a32,
      hatColor: 0x3b4450
    },
    {
      id: "marek_p",
      name: "Marek P.",
      archetype: "Ex-Tier-2 Automotive Press Operator",
      baseWage: 30,
      unitsPerHour: 3.5,
      qualityPct: 97.0,
      reliabilityPct: 94,
      preferredStation: "manual_assembly",
      negotiationStyle: "proud",
      minAcceptRatio: 0.96,
      walkOffRatio: 0.91,
      traits: ["3.5 u/hr Top Speed", "Tier-2 Veteran", "Hates Lowballing"],
      bio: "Laid off when a Macomb stamping shop moved south. Works like a machine, but walks immediately if you disrespect his rate.",
      specialPerk: "press_veteran",
      shirtColor: 0x3e4854,
      hatColor: 0xb85230
    },
    {
      id: "elena_s",
      name: "Elena S.",
      archetype: "Detail-Obsessed Electronics Solderer",
      baseWage: 26,
      unitsPerHour: 2.5,
      qualityPct: 99.2,
      reliabilityPct: 95,
      preferredStation: "leak_dyno_qc",
      negotiationStyle: "methodical",
      minAcceptRatio: 0.91,
      walkOffRatio: 0.83,
      traits: ["99.2% QC Ace", "Zero Escapes", "Torque Spec Hawk"],
      bio: "Between aerospace harness contracts. Logs every pressure-decay reading by hand and catches microscopic pinched O-rings.",
      specialPerk: "qc_hawk",
      shirtColor: 0x325c78,
      hatColor: 0x4ca3c7
    },
    {
      id: "big_ray",
      name: "Big Ray",
      archetype: "Shipping Dock & Crate Speedster",
      baseWage: 20,
      unitsPerHour: 3.2,
      qualityPct: 93.5,
      reliabilityPct: 90,
      preferredStation: "pack_ship",
      negotiationStyle: "straight",
      minAcceptRatio: 0.85,
      walkOffRatio: 0.75,
      traits: ["2x Packing Speed", "Heavy Lifter", "Freight Ready"],
      bio: "Loads pallets, tapes foam cartons in 12 seconds flat, and knows every UPS freight dock driver on Eight Mile.",
      specialPerk: "double_pack",
      shirtColor: 0x5c4b2e,
      hatColor: 0xe6a23c
    },
    {
      id: "jules_d",
      name: "Jules D.",
      archetype: "Part-Time Gig Mechanic",
      baseWage: 21,
      unitsPerHour: 2.7,
      qualityPct: 94.5,
      reliabilityPct: 89,
      preferredStation: "prep_deburr",
      negotiationStyle: "pragmatic",
      minAcceptRatio: 0.87,
      walkOffRatio: 0.78,
      traits: ["Solid Generalist", "Cash End-of-Day", "Multi-Station"],
      bio: "Turns wrenches on mobile brake jobs three days a week. Flexible on any folding table as long as cash hits his hand at 5 PM.",
      specialPerk: "generalist",
      shirtColor: 0x4b5842,
      hatColor: 0x2c333d
    }
  ];

  const INVESTORS = [
    {
      id: "uncle_ray",
      name: "Uncle Ray & Local Friends/Family",
      shortName: "Uncle Ray (F&F)",
      type: "equity_safe",
      instrument: "Post-Money SAFE / 6% Simple Note",
      checkSize: 25000,
      minCheck: 15000,
      maxCheck: 35000,
      baseEquityPct: 6.5,
      minEquityPct: 4.0,
      maxEquityPct: 10.0,
      baseValuationCap: 385000,
      aprPct: 6.0,
      dailyPayment: 0,
      rebatePerUnit: 0,
      rebateUnits: 0,
      minReadiness: 15,
      badge: "$25K SAFE",
      persona: "Retired Macomb County HVAC contractor who trusts hard work, hates buzzwords, and wants honest garage math.",
      mandate: "Low bar, fast close. Wants honest unit economics and proof you are not burning rent money on vanity gear.",
      questions: [
        {
          id: "ray_q1",
          topic: "Garage Unit Economics",
          prompt: "Kid, I ran heating trucks for thirty years. Forget Silicon Valley slides. When you sell one valve, how much real cash stays in your pocket after parts and day-labor?",
          options: [
            {
              label: "Cite audited live contribution margin & gross margin %",
              kind: "metric_proof",
              metricKey: "grossMarginPct",
              threshold: 35,
              passDelta: 22,
              failDelta: -12,
              passReply: "Now that is real shop math. Positive margin even out of a two-car garage tells me you actually count bolts.",
              failReply: "Wait a second, your own ledger shows margin under 35% right now. Tighten your kit cost or crew output before promising profits."
            },
            {
              label: "Walk through small-lot $78 kit costs dropping to $54 bulk MOQ",
              kind: "honest",
              delta: 14,
              reply: "Fair enough. Volume price breaks on billet housings make sense, I have fought metal houses for thirty years."
            },
            {
              label: "Claim hardware margins do not matter once we get viral scale",
              kind: "bluff",
              delta: -16,
              reply: "Do not give me tech-bro nonsense at my kitchen table. Metal costs money every single day."
            }
          ]
        },
        {
          id: "ray_q2",
          topic: "Customer Proof",
          prompt: "Are Detroit buyers actually paying real invoices, or are you still handing out free samples to buddies?",
          options: [
            {
              label: "Show signed Meridian Auto PO & real shipped units",
              kind: "metric_proof",
              metricKey: "unitsShipped",
              threshold: 1,
              passDelta: 22,
              failDelta: -14,
              passReply: "Meridian Auto cut a real Purchase Order and took delivery? That changes everything. Your Aunt Linda will be thrilled.",
              failReply: "You have zero shipped paid units on the books yet! Get at least one real batch out the door before telling me Detroit is buying."
            },
            {
              label: "Show the 82C bench dyno printout and active pilot backlog",
              kind: "honest",
              delta: 13,
              reply: "Zero bypass leak on the dyno is slick engineering. Get those first boxes onto a UPS truck fast."
            },
            {
              label: "Promise five automakers are verbally ready to sign next week",
              kind: "bluff",
              delta: -14,
              reply: "Verbal promises do not pay Home Depot helpers on Friday afternoon."
            }
          ]
        },
        {
          id: "ray_q3",
          topic: "Use of $25K Funds",
          prompt: "If I wire twenty-five grand from my savings tomorrow, where does every single dollar go in the next sixty days?",
          options: [
            {
              label: "Bulk 25-kit MOQ aluminum buys, day-labor payroll & leak test rig",
              kind: "honest",
              delta: 18,
              reply: "Inventory, hands on the tables, and quality checks. That is exactly how you grow a real shop."
            },
            {
              label: "Bridge Net-30 Meridian Auto receivables so cash never runs dry",
              kind: "metric_proof",
              metricKey: "readinessScore",
              threshold: 35,
              passDelta: 20,
              failDelta: -8,
              passReply: "Smart. Net-30 terms kill more good contractors than bad work ever did. Bridging AR is disciplined.",
              failReply: "You need stronger pilot traction and live receivables first before working-capital bridging makes sense."
            },
            {
              label: "Rent a downtown showroom loft and hire a branding agency",
              kind: "bluff",
              delta: -18,
              reply: "A branding agency? For a coolant valve under a hood? Keep my checkbook closed."
            }
          ]
        },
        {
          id: "ray_q4",
          topic: "Downside Protection",
          prompt: "Last thing. What happens if Meridian drags payment past 30 days or a helper ruins a batch?",
          options: [
            {
              label: "Point to live First-Pass Yield (FPY %) & 100% leak-test gate",
              kind: "metric_proof",
              metricKey: "fpyPct",
              threshold: 92,
              passDelta: 20,
              failDelta: -10,
              passReply: "Over 92% first-pass yield out of a garage means you are catching scrap before it leaves the driveway. I am in.",
              failReply: "Your actual yield is below 92%. Put a sharp QC helper on the leak bench before scaling payroll."
            },
            {
              label: "Commit to invoice factoring at 95% cash & personal bench oversight",
              kind: "honest",
              delta: 14,
              reply: "Practical backup plan. You know how to keep the lights on when big customers drag their feet."
            },
            {
              label: "Say nothing can go wrong because the wax physics are foolproof",
              kind: "bluff",
              delta: -12,
              reply: "Nothing in a shop is foolproof. Respect the floor or the floor humbles you."
            }
          ]
        }
      ]
    },
    {
      id: "sba_bank",
      name: "SBA 7(a) / Community Bank Loan",
      shortName: "SBA 7(a) Bank",
      type: "debt",
      instrument: "Non-Dilutive SBA 7(a) Term Loan (0% Equity)",
      checkSize: 85000,
      minCheck: 50000,
      maxCheck: 110000,
      baseEquityPct: 0,
      minEquityPct: 0,
      maxEquityPct: 0,
      baseValuationCap: 0,
      aprPct: 10.5,
      minAprPct: 9.2,
      maxAprPct: 12.5,
      dailyPayment: 240,
      rebatePerUnit: 0,
      rebateUnits: 0,
      minReadiness: 35,
      badge: "$85K Debt | 0% Equity",
      persona: "Conservative Michigan commercial loan officer underwriting cash flow, DSCR coverage, and personal guarantees.",
      mandate: "Zero equity dilution! Demands proven signed POs, positive gross margin >= 35%, DSCR coverage, and personal guarantee.",
      questions: [
        {
          id: "sba_q1",
          topic: "Gross Margin Underwriting",
          prompt: "SBA 7(a) credit committee requires verified gross margins of at least 35% before we underwrite $85,000 in equipment and working capital. Show me your live unit ledger.",
          options: [
            {
              label: "Submit live audited gross margin (>= 35% required)",
              kind: "metric_proof",
              metricKey: "grossMarginPct",
              threshold: 35,
              passDelta: 24,
              failDelta: -18,
              passReply: "Verified on your ledger. Gross margin clears our 35% underwriting floor with solid contribution per valve.",
              failReply: "Credit decline warning: your live gross margin is below 35%. Cut unit COGS or raise ASP before debt service."
            },
            {
              label: "Present pro-forma CNC margin expansion once the bay is leased",
              kind: "honest",
              delta: 10,
              reply: "Pro-forma projections help context, though SBA underwriters weight historical unit economics much heavier."
            },
            {
              label: "Estimate 80% gross margin without checking current garage labor",
              kind: "bluff",
              delta: -18,
              reply: "Our analyst cross-checked your BOM and day-labor payroll. Inflated margin estimates fail bank due diligence."
            }
          ]
        },
        {
          id: "sba_q2",
          topic: "Signed Purchase Orders & DSCR",
          prompt: "Debt service on $85,000 at 10.5% APR runs roughly $240 per operating day. Do you have signed OEM Purchase Orders supporting a 1.25x DSCR?",
          options: [
            {
              label: "Present signed Meridian Auto POs & fulfilled shipment invoices",
              kind: "metric_proof",
              metricKey: "hasSignedPoOrShipped",
              threshold: 1,
              passDelta: 22,
              failDelta: -18,
              passReply: "A signed Meridian Auto PO plus real invoice history gives credit committee tangible commercial backing.",
              failReply: "You have no active or completed OEM Purchase Orders on file. Banks cannot lend against hopes alone."
            },
            {
              label: "Offer equipment collateral pledge + personal guarantee on the note",
              kind: "honest",
              delta: 13,
              reply: "SBA 7(a) mandates a personal guarantee above 20% ownership anyway, and hard CNC collateral improves recovery."
            },
            {
              label: "Ask to defer all interest and principal for two years with no guarantee",
              kind: "bluff",
              delta: -16,
              reply: "This is a federally guaranteed community bank loan, not a grant. Standard amortization and personal guarantee apply."
            }
          ]
        },
        {
          id: "sba_q3",
          topic: "Working Capital & Net-30 Gap",
          prompt: "Detroit OEMs pay Net-30 to Net-60 while your day-labor crew expects cash daily. How will you avoid a liquidity crunch?",
          options: [
            {
              label: "Cite live cash runway & active AR aging discipline",
              kind: "metric_proof",
              metricKey: "runwayDays",
              threshold: 12,
              passDelta: 20,
              failDelta: -10,
              passReply: "Clean liquidity buffer. Keeping positive runway alongside Net-30 AR keeps your covenants green.",
              failReply: "Your cash runway is tight right now. You need tighter daily burn control or factored AR before taking debt."
            },
            {
              label: "Ring-fence 35% of loan proceeds strictly for Net-30 working capital",
              kind: "honest",
              delta: 15,
              reply: "Disciplined treasury split: 65% productive tooling and lease deposit, 35% working-capital cushion."
            },
            {
              label: "Spend 100% of the loan on machinery day one and hope invoices pay early",
              kind: "bluff",
              delta: -15,
              reply: "Automakers never pay early. Running zero cash buffer is the number-one small-shop default trigger."
            }
          ]
        },
        {
          id: "sba_q4",
          topic: "Quality & Chargeback Risk",
          prompt: "One OEM quality chargeback can wipe out a small borrower's equity. What proves your garage parts will not come back rejected?",
          options: [
            {
              label: "Submit live First-Pass Yield (>= 94% FPY) & CpK test records",
              kind: "metric_proof",
              metricKey: "fpyPct",
              threshold: 94,
              passDelta: 22,
              failDelta: -12,
              passReply: "Strong First-Pass Yield and serialized pressure-decay logs. Credit committee is ready to issue a commitment letter.",
              failReply: "Your FPY is below 94%. High scrap eats directly into debt service coverage."
            },
            {
              label: "Mandate 100% benchtop pressure-decay leak screening before shipment",
              kind: "honest",
              delta: 14,
              reply: "100% end-of-line screening is a sound operational covenant we can write into the loan agreement."
            },
            {
              label: "Skip leak testing to double daily shipments and repay faster",
              kind: "bluff",
              delta: -20,
              reply: "Skipping QC on automotive cooling hardware creates catastrophic recall liability. Hard no."
            }
          ]
        }
      ]
    },
    {
      id: "great_lakes_angels",
      name: "Great Lakes Hardware Angels",
      shortName: "Great Lakes Angels",
      type: "equity_priced",
      instrument: "Priced Seed / SAFE (10-16% Equity)",
      checkSize: 150000,
      minCheck: 100000,
      maxCheck: 200000,
      baseEquityPct: 13.0,
      minEquityPct: 10.0,
      maxEquityPct: 16.0,
      baseValuationCap: 1150000,
      aprPct: 0,
      dailyPayment: 0,
      rebatePerUnit: 0,
      rebateUnits: 0,
      minReadiness: 42,
      badge: "$150K | 10-16% Eq",
      persona: "Syndicate of retired Detroit Tier-1 VPs and tooling founders. Sharp, cynical about slideware, obsessed with BOM cost-down.",
      mandate: "Drills hard on BOM cost-down curve ($78 -> $21), Net-60 working capital crunch, and Meridian Auto customer concentration.",
      questions: [
        {
          id: "gla_q1",
          topic: "BOM Cost-Down Curve",
          prompt: "You are paying $54 to $78 a kit for billet housings in a garage. How on earth do you get ThermoLock-82 down to $21 COGS before Meridian squeezes your price?",
          options: [
            {
              label: "Show live garage COGS & step-down path: In-house VMC CNC -> Cast/PPS-GF40 ($21)",
              kind: "metric_proof",
              metricKey: "grossMarginPct",
              threshold: 40,
              passDelta: 22,
              failDelta: -12,
              passReply: "You already hold >40% gross margin in manual billet mode, and moving to 3-axis VMC + bridge die-casting hits $21 cleanly.",
              failReply: "Your current gross margin is under 40%. Prove you can control garage COGS before pitching a $21 future curve."
            },
            {
              label: "Break down 6061 billet ($22.50) -> cast housing ($6.80) + bulk wax cups",
              kind: "honest",
              delta: 16,
              reply: "Good breakdown. The housing and dome cap are 60% of your BOM; attacking those two parts unlocks Tier-1 economics."
            },
            {
              label: "Assume suppliers will cut prices 70% automatically once we ask nicely",
              kind: "bluff",
              delta: -16,
              reply: "Suppliers do not give 70% discounts for smiles. You need tooling, process change, and volume commitments."
            }
          ]
        },
        {
          id: "gla_q2",
          topic: "Meridian Auto Customer Concentration",
          prompt: "Right now almost 100% of your revenue depends on Arthur Vance at Meridian Auto. If Meridian changes buyers next quarter, you are dead. What is your plan?",
          options: [
            {
              label: "Cite live shipped traction + pipeline to Great Lakes Fleet & Apex Thermal",
              kind: "metric_proof",
              metricKey: "unitsShipped",
              threshold: 12,
              passDelta: 22,
              failDelta: -12,
              passReply: "Shipping 12+ validated pilot units to Meridian is the exact reference proof Great Lakes Fleet and Apex Tier-1 need to sign.",
              failReply: "You have not even finished Meridian's 12-unit pilot yet. Nail your first customer before claiming multi-OEM diversification."
            },
            {
              label: "Own the concentration risk and target Net-15 commercial fleets next",
              kind: "honest",
              delta: 15,
              reply: "Honest answer. Commercial cold-weather fleets pay Net-15 and break single-OEM hostage risk fast."
            },
            {
              label: "Claim Meridian would never dual-source because they love our garage vibe",
              kind: "bluff",
              delta: -18,
              reply: "Every Detroit purchasing director dual-sources the second they smell supplier leverage. Wake up."
            }
          ]
        },
        {
          id: "gla_q3",
          topic: "Net-60 Working Capital Crunch",
          prompt: "When you win a 250-unit production award on Net-60 terms, you have to buy $15K of parts and pay crew wages two months before seeing a dime. How do you survive growth?",
          options: [
            {
              label: "Pair this $150K seed with 95% AR factoring & Net-30 vendor negotiation",
              kind: "honest",
              delta: 17,
              reply: "Smart cash-conversion playbook. Turning Net-60 AR into instant working cash keeps the floor fed."
            },
            {
              label: "Show live positive runway, low burn & proven pilot collection discipline",
              kind: "metric_proof",
              metricKey: "readinessScore",
              threshold: 55,
              passDelta: 22,
              failDelta: -10,
              passReply: "Your readiness score and cash discipline show you actually track the cash conversion cycle, not just bookings.",
              failReply: "Your current business metrics are still early-stage. Tighten burn and ship more pilot volume to prove readiness."
            },
            {
              label: "Tell Meridian they have to prepay 100% cash up front",
              kind: "bluff",
              delta: -15,
              reply: "Tell a Detroit OEM to prepay 100% and Arthur Vance will hang up before you finish the sentence."
            }
          ]
        },
        {
          id: "gla_q4",
          topic: "Manual Crew to Light Machine Shop",
          prompt: "Hiring Home Depot helpers on folding tables got you through the pilot. How do you transition into a real 2,500 sq ft leased bay without quality collapsing?",
          options: [
            {
              label: "Show live FPY (>= 95%) & convert top proven helpers to W-2 bench leads",
              kind: "metric_proof",
              metricKey: "fpyPct",
              threshold: 95,
              passDelta: 22,
              failDelta: -11,
              passReply: "95%+ FPY with day-laborers proves your fixture discipline works. Promoting your best hands to W-2 is how great shops start.",
              failReply: "Your FPY is below 95% today. Fix torque poka-yoke and leak checks before leasing industrial square footage."
            },
            {
              label: "Deploy $150K into 2,500 sq ft flex bay, 3-axis VMC & 100% leak fixture",
              kind: "honest",
              delta: 15,
              reply: "Focused CapEx. Lease the flex bay, bring housings in-house, and lock down leak-test repeatability."
            },
            {
              label: "Keep twenty day-laborers crammed in your residential driveway",
              kind: "bluff",
              delta: -16,
              reply: "Code enforcement and an OEM quality audit would shut that down in forty-eight hours."
            }
          ]
        }
      ]
    },
    {
      id: "motor_city_vc",
      name: "Motor City Frontier Ventures",
      shortName: "Motor City VC",
      type: "equity_vc",
      instrument: "Hardtech Seed VC ($500K, 18-26% Equity)",
      checkSize: 500000,
      minCheck: 350000,
      maxCheck: 650000,
      baseEquityPct: 22.0,
      minEquityPct: 18.0,
      maxEquityPct: 26.0,
      baseValuationCap: 2250000,
      aprPct: 0,
      dailyPayment: 0,
      rebatePerUnit: 0,
      rebateUnits: 0,
      minReadiness: 58,
      badge: "$500K VC | 18-26% Eq",
      persona: "Institutional Detroit hardtech seed fund backing robotics, industrial automation, and defensible Tier-1 IP.",
      mandate: "Demands scalable path to 10,000+ units/yr, CNC/robotics CapEx plan, IATF-16949 quality plan, and defensible wax-pellet IP moat.",
      questions: [
        {
          id: "vc_q1",
          topic: "Defensible IP Moat (ThermoLock-82)",
          prompt: "We see ten garage parts a week. Why cannot Bosch or BorgWarner copy your ThermoLock-82 wax valve in six months?",
          options: [
            {
              label: "Cite audited dyno gain (+13.4% cold efficiency, 0.0 sccm) + wax-pellet patent claims",
              kind: "metric_proof",
              metricKey: "dynoVerified",
              threshold: 1,
              passDelta: 22,
              failDelta: -18,
              passReply: "Zero-ECU copper-paraffin geometry hitting <1 sccm cold isolation with fail-safe relief gives real utility-patent teeth.",
              failReply: "You do not even have a completed dyno verification packet yet. We never write a $500K check on unverified physics."
            },
            {
              label: "Detail provisional patent on dual-action spool + fail-safe wave-spring stack",
              kind: "honest",
              delta: 14,
              reply: "Filing around the integrated fail-safe spool and EPDM seal stack creates genuine switching friction for incumbents."
            },
            {
              label: "Say we will stay secret and never file patents so nobody sees it",
              kind: "bluff",
              delta: -18,
              reply: "One competitor buys a single valve off a test fleet, tears it down in an afternoon, and copies it legally."
            }
          ]
        },
        {
          id: "vc_q2",
          topic: "Path to 10,000+ Units/Year & CNC Robotics",
          prompt: "A $500,000 seed check is not for folding tables. How do you bridge from garage batches to 10,000+ units/year with CNC and robotic cells?",
          options: [
            {
              label: "Prove pilot scale (>= 12 shipped units) + staged VMC -> Cobot -> 6-Axis roadmap",
              kind: "metric_proof",
              metricKey: "unitsShipped",
              threshold: 12,
              passDelta: 24,
              failDelta: -16,
              passReply: "Shipping a real 12+ unit OEM pilot proves execution speed. Pair that with staged CNC + cobot CapEx and we see a venture-scale factory.",
              failReply: "Come back when you have shipped real paid pilot units. Zero shipped volume makes a 10,000-unit factory slide pure fiction."
            },
            {
              label: "Allocate $500K: $180K flex bay & CNC mills, $140K PPAP/CMM, $180K working capital",
              kind: "honest",
              delta: 15,
              reply: "Clean capital allocation. Enough runway to hit Stage 2/3 production milestones before Series A."
            },
            {
              label: "Buy a $450K lights-out robot cell before locking down Gen 2 design",
              kind: "bluff",
              delta: -18,
              reply: "Automating an unstable Gen 1 billet design burns the entire round before first PPAP sign-off."
            }
          ]
        },
        {
          id: "vc_q3",
          topic: "IATF-16949 & Automotive Quality",
          prompt: "Tier-1 awards live or die on IATF-16949, PPAP Level 3, and <50 PPM defect rates. Can your team hold automotive CpK?",
          options: [
            {
              label: "Present live audited FPY (>= 95%) & CpK trajectory with inline leak testing",
              kind: "metric_proof",
              metricKey: "fpyPct",
              threshold: 95,
              passDelta: 23,
              failDelta: -14,
              passReply: "Holding >= 95% FPY even on manual benches demonstrates real quality culture. Hiring an APQP engineer next locks down IATF.",
              failReply: "Your live FPY is below 95%. OEM SQEs will red-flag your plant audit unless quality tightens first."
            },
            {
              label: "Commit to ISO 9001 -> IATF LoC audit, CMM metrology & Poka-Yoke torque guns",
              kind: "honest",
              delta: 14,
              reply: "Right regulatory sequence: ISO 9001 first, IATF Letter of Conformance on the pilot plant, then full certification."
            },
            {
              label: "Treat automotive PPAP paperwork as optional startup bureaucracy",
              kind: "bluff",
              delta: -20,
              reply: "Skip PPAP and you never get paid on a single OEM production award. Instant pass."
            }
          ]
        },
        {
          id: "vc_q4",
          topic: "Scale Unit Economics & Exit Path",
          prompt: "At $21 CNC/cast COGS and $118-$168 ASP across Gen 2 through Gen 5 EV manifolds, what makes this a $100M+ outcome?",
          options: [
            {
              label: "Cite live readiness score (>= 60), gross margin & 5-gen EV manifold roadmap",
              kind: "metric_proof",
              metricKey: "readinessScore",
              threshold: 60,
              passDelta: 24,
              failDelta: -12,
              passReply: "Strong execution score, real margin today, and a credible bridge from ICE split-cooling into 8-port EV heat-pump manifolds. Let us talk terms.",
              failReply: "Your readiness score is below 60. Build more traction, FPY, and backlog before expecting a top-tier VC term sheet."
            },
            {
              label: "Land with Gen 1/2 ICE fleets, expand into Gen 4 Hybrid & Gen 5 EV thermal modules",
              kind: "honest",
              delta: 15,
              reply: "Classic wedge strategy: get your vendor code inside Detroit on passive valves, then expand wallet share on EV platforms."
            },
            {
              label: "Pivot into software-only subscriptions and stop making hardware",
              kind: "bluff",
              delta: -16,
              reply: "We are a hardtech fund backing physical manufacturing moats, not another SaaS dashboard."
            }
          ]
        }
      ]
    },
    {
      id: "meridian_advance",
      name: "Meridian Auto Tooling Deposit",
      shortName: "Meridian Advance",
      type: "oem_advance",
      instrument: "Strategic OEM PO Advance (0% Equity, $15/u Rebate)",
      checkSize: 120000,
      minCheck: 80000,
      maxCheck: 150000,
      baseEquityPct: 0,
      minEquityPct: 0,
      maxEquityPct: 0,
      baseValuationCap: 0,
      aprPct: 0,
      dailyPayment: 0,
      rebatePerUnit: 15,
      minRebatePerUnit: 12,
      maxRebatePerUnit: 20,
      rebateUnits: 8000,
      minReadiness: 48,
      badge: "$120K Advance | 0% Eq",
      persona: "Arthur Vance, Director of Powertrain Procurement at Meridian Auto. Ruthless on quality and delivery, generous when you deliver.",
      mandate: "Zero equity dilution! Repaid via $15/unit rebate on your next 8,000 units. Requires >= 96% FPY on shipped Pilot PO.",
      questions: [
        {
          id: "mer_q1",
          topic: "Pilot Quality Gate (>= 96% FPY)",
          prompt: "Arthur Vance here. Before I ask Meridian's CFO to wire $120,000 in non-dilutive tooling advance, prove your Pilot build quality hit at least 96% First-Pass Yield.",
          options: [
            {
              label: "Present audited live First-Pass Yield (>= 96% FPY required)",
              kind: "metric_proof",
              metricKey: "fpyPct",
              threshold: 96,
              passDelta: 26,
              failDelta: -20,
              passReply: "96%+ First-Pass Yield verified by our receiving lab. Zero cold-box leaks. That earns my internal sponsorship.",
              failReply: "Receiving shows your FPY is under 96%. I cannot take a sub-96% supplier to Meridian's CFO for a tooling advance."
            },
            {
              label: "Commit to 100% serialized leak-test certificates in every foam box",
              kind: "honest",
              delta: 12,
              reply: "Serialized leak slips are mandatory for pilot release, though CFO still watches actual yield numbers."
            },
            {
              label: "Tell Arthur that 85% yield is fine if we throw in two extra spare valves",
              kind: "bluff",
              delta: -22,
              reply: "One leaking valve on our winter test mule costs $40,000 in dyno downtime. Spare parts do not fix bad quality."
            }
          ]
        },
        {
          id: "mer_q2",
          topic: "Pilot Delivery Execution",
          prompt: "My test fleet schedule waits for nobody. Have you actually fulfilled our 12-unit Pilot Purchase Order on schedule?",
          options: [
            {
              label: "Verify >= 12 shipped ThermoLock-82 units & on-time delivery",
              kind: "metric_proof",
              metricKey: "unitsShipped",
              threshold: 12,
              passDelta: 24,
              failDelta: -18,
              passReply: "Twelve units delivered and mounted on our cold-climate mules. You did what three bigger suppliers could not.",
              failReply: "Finish shipping all 12 pilot units first. Meridian never wires tooling advances before pilot completion."
            },
            {
              label: "Show active garage crew stations & daily shift output ramping fast",
              kind: "honest",
              delta: 12,
              reply: "Good hustle getting extra hands on benches, just make sure those 12 pilot valves hit our Detroit dock."
            },
            {
              label: "Ask for the $120K upfront before shipping a single pilot unit",
              kind: "bluff",
              delta: -18,
              reply: "Procurement does not fund garages on faith. Deliver the pilot first."
            }
          ]
        },
        {
          id: "mer_q3",
          topic: "$15/Unit Rebate Economics",
          prompt: "We structure this $120,000 deposit as a $15/unit invoice rebate over your next 8,000 valves. Can your unit margin absorb a $15 rebate without bleeding cash?",
          options: [
            {
              label: "Prove live gross margin >= 38% today & $21 CNC scale COGS tomorrow",
              kind: "metric_proof",
              metricKey: "grossMarginPct",
              threshold: 38,
              passDelta: 22,
              failDelta: -12,
              passReply: "Clean math. Even after a $15 rebate you clear healthy margin in CNC production and keep 100% of your equity.",
              failReply: "Your current margin is too thin to absorb a $15/unit rebate cleanly. Lower your unit cost first."
            },
            {
              label: "Use the $120K directly for 2,500 sq ft flex bay + 3-axis CNC cost-down",
              kind: "honest",
              delta: 15,
              reply: "Exactly why I am offering it: buy the CNC capacity so our Gen 2 volume price drops and your margin climbs."
            },
            {
              label: "Plan to raise unit price by $25 later to secretly offset the rebate",
              kind: "bluff",
              delta: -18,
              reply: "Our contract locks annual price caps with 2% productivity givebacks. Never play pricing games with OEM procurement."
            }
          ]
        },
        {
          id: "mer_q4",
          topic: "Dedicated Capacity Guarantee",
          prompt: "If Meridian fronts $120K for your lease and tooling, will you reserve priority line capacity for our 250-unit Gen 2 launch?",
          options: [
            {
              label: "Commit dedicated flex-bay capacity + priority allocation on Gen 2",
              kind: "honest",
              delta: 18,
              reply: "Deal. Give Meridian first right of capacity on the new floor and I will walk the wire authorization straight to treasury."
            },
            {
              label: "Show live positive cash & active crew proving immediate ramp readiness",
              kind: "metric_proof",
              metricKey: "readinessScore",
              threshold: 50,
              passDelta: 20,
              failDelta: -10,
              passReply: "Your operation metrics look solid. Let us finalize the tooling deposit schedule.",
              failReply: "Tighten your operational metrics so treasury sees a bankable supplier."
            },
            {
              label: "Refuse any capacity priority because you might sell to rivals first",
              kind: "bluff",
              delta: -16,
              reply: "Then ask a rival to write your $120K tooling check."
            }
          ]
        }
      ]
    }
  ];

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function makeRng(seed) {
    let s = (Math.abs(Math.floor(seed || 1)) % 2147483647) || 1;
    return function () {
      s = (s * 48271) % 2147483647;
      return (s - 1) / 2147483646;
    };
  }

  function addSimLog(s, msg) {
    if (!Array.isArray(s.log)) s.log = [];
    s.log.unshift("Day " + (s.day || 1) + ": " + msg);
    if (s.log.length > 40) s.log.length = 40;
  }

  function createDefaultAct2State(day) {
    return {
      poolDay: 0,
      poolRefreshCount: 0,
      dailyPool: [],
      crew: [], // [{ id, name, archetype, agreedRate, askRate, unitsPerHour, qualityPct, reliabilityPct, stationId, morale, loyalty, shiftsWorked, w2Converted, w2Requested, specialPerk, shirtColor, hatColor }]
      shiftCount: 0,
      totalCrewUnits: 0,
      totalCrewScrap: 0,
      totalWagesPaid: 0,
      shiftHistory: [], // last 8 shifts
      lastShiftReport: null,
      pitchSession: null, // active investor pitch/term-sheet session
      closedRounds: [], // [{ investorId, name, type, checkSize, equityPct, valuationCap, aprPct, rebatePerUnit, rebateUnits, closedDay }]
      capTable: {
        founderPct: 100.0,
        investorHolders: [], // [{ investorId, name, equityPct, investedUsd, valuationCap }]
        totalInvestorPct: 0.0,
        totalRaisedUsd: 0,
        totalEquityRaisedUsd: 0,
        totalDebtRaisedUsd: 0,
        oemAdvanceRaisedUsd: 0,
        oemRebatePerUnit: 0,
        oemRebateUnitsLeft: 0
      },
      act3FactoryLeaseUnlocked: false,
      act3FactoryLeaseSigned: false,
      pilotPromptShown: false
    };
  }

  function ensureAct2State(state) {
    const s = clone(state);
    if (!s.act2) {
      s.act2 = createDefaultAct2State(s.day || 1);
    }
    if (!s.act2.dailyPool || s.act2.dailyPool.length === 0) {
      s.act2.dailyPool = buildDailyPoolArray(s, (s.day || 1) * 101 + (s.act2.poolRefreshCount || 0) * 17);
      s.act2.poolDay = s.day || 1;
    }
    return s;
  }

  function interviewsApi() {
    return (typeof globalThis !== "undefined" && globalThis.EPIPHANY_INTERVIEWS) || null;
  }

  function buildDailyPoolArray(state, seed) {
    const rng = makeRng(seed);
    const hiredIds = new Set(((state.act2 && state.act2.crew) || []).map(function (c) { return c.id; }));
    const pool = DAY_LABOR_ROSTER.map(function (w) {
      const jitter = Math.round((rng() - 0.5) * 2); // -1, 0, or +1 daily market variance
      const askRate = Math.max(13, w.baseWage + jitter);
      const isHired = hiredIds.has(w.id);
      return {
        id: w.id,
        name: w.name,
        archetype: w.archetype,
        baseWage: w.baseWage,
        askRate: askRate,
        unitsPerHour: w.unitsPerHour,
        qualityPct: w.qualityPct,
        reliabilityPct: w.reliabilityPct,
        preferredStation: w.preferredStation,
        negotiationStyle: w.negotiationStyle,
        minAcceptRatio: w.minAcceptRatio,
        walkOffRatio: w.walkOffRatio,
        traits: w.traits.slice(),
        bio: w.bio,
        specialPerk: w.specialPerk,
        shirtColor: w.shirtColor,
        hatColor: w.hatColor,
        status: isHired ? "hired" : "available", // available | countered | hired | walked
        counterRate: null,
        lastQuote: isHired ? "Already on your garage crew." : "Waiting by the lumber exit at 6:30 AM."
      };
    });
    // Interviews: a game with interview state uses each candidate's hidden true values (see interviews.js).
    const IV = interviewsApi();
    return IV ? IV.applyVariantsToPool(state, pool) : pool;
  }

  // ===================== PART 1A: Home Depot Day-Labor Recruiting & Garage Crew =====================

  function depotPool(state, seedOverride) {
    const s = ensureAct2State(state);
    const needRefresh = typeof seedOverride === "number" || s.act2.poolDay !== (s.day || 1) || s.act2.dailyPool.length === 0;
    if (needRefresh) {
      const seed = typeof seedOverride === "number"
        ? seedOverride
        : ((s.day || 1) * 101 + (s.act2.poolRefreshCount || 0) * 17);
      s.act2.dailyPool = buildDailyPoolArray(s, seed);
      s.act2.poolDay = s.day || 1;
    }
    return {
      state: s,
      ok: true,
      lotTime: "6:30 AM",
      location: "Home Depot Parking Lot (8 Mile & Woodward)",
      candidates: s.act2.dailyPool
    };
  }

  function refreshDepotPool(state) {
    const s = ensureAct2State(state);
    s.act2.poolRefreshCount = (s.act2.poolRefreshCount || 0) + 1;
    const seed = (s.day || 1) * 101 + s.act2.poolRefreshCount * 31;
    s.act2.dailyPool = buildDailyPoolArray(s, seed);
    s.act2.poolDay = s.day || 1;
    return { state: s, ok: true, candidates: s.act2.dailyPool };
  }

  function findOpenStation(crew, preferredStation) {
    const used = new Set(crew.map(function (c) { return c.stationId; }));
    if (preferredStation && !used.has(preferredStation)) return preferredStation;
    for (let i = 0; i < GARAGE_STATIONS.length; i++) {
      if (!used.has(GARAGE_STATIONS[i].id)) return GARAGE_STATIONS[i].id;
    }
    return null;
  }

  function negotiateWorker(state, workerId, offeredHourlyRate, tierHint) {
    const s = ensureAct2State(state);
    const pool = s.act2.dailyPool;
    const idx = pool.findIndex(function (c) { return c.id === workerId; });
    if (idx === -1) {
      return { state: s, ok: false, outcome: "not_found", reason: "Worker not found in today's Home Depot lot." };
    }
    const cand = pool[idx];
    if (cand.status === "hired") {
      return { state: s, ok: false, outcome: "already_hired", reason: cand.name + " is already on your garage crew." };
    }
    if (cand.status === "walked") {
      return { state: s, ok: false, outcome: "walked", reason: cand.name + " already walked off today. Try another worker or refresh the lot." };
    }
    if (s.act2.crew.length >= MAX_GARAGE_STATIONS) {
      return { state: s, ok: false, outcome: "garage_full", reason: "All 4 garage folding-table stations are occupied. Dismiss a helper first." };
    }

    let offer = Number(offeredHourlyRate);
    if (!Number.isFinite(offer) || offer <= 0) {
      if (tierHint === "lowball") offer = Math.max(10, Math.round(cand.askRate * 0.80));
      else if (tierHint === "premium") offer = Math.round(cand.askRate * 1.15);
      else offer = cand.askRate;
    }
    offer = Math.max(10, Math.round(offer));

    const ratio = offer / cand.askRate;
    // Interviews: rapport and leverage earned in conversation move what this candidate accepts.
    const IV = interviewsApi();
    const ivRatios = IV ? IV.negotiationRatios(s, cand) : cand;

    // Severe lowball triggers immediate walk-off
    if (ratio < ivRatios.walkOffRatio) {
      cand.status = "walked";
      cand.lastQuote = cand.negotiationStyle === "proud"
        ? ("$" + offer + "/hr? I ran Tier-2 presses for 15 years. Do not waste my morning.")
        : ("$" + offer + "/hr will not even cover gas and lunch. I am catching another truck.");
      addSimLog(s, cand.name + " walked off at the Home Depot lot after a $" + offer + "/hr lowball offer (ask $" + cand.askRate + "/hr).");
      return {
        state: s,
        ok: true,
        accepted: false,
        outcome: "walked",
        worker: cand,
        quote: cand.lastQuote
      };
    }

    // Middle lowball triggers counter-offer (unless already countered and they met counter)
    const effectiveMin = cand.counterRate ? cand.counterRate : Math.ceil(cand.askRate * ivRatios.minAcceptRatio);
    if (offer < effectiveMin) {
      const counter = Math.max(effectiveMin, Math.ceil((cand.askRate + offer) / 2));
      cand.status = "countered";
      cand.counterRate = counter;
      cand.lastQuote = "Too tight at $" + offer + "/hr. Meet me at $" + counter + "/hr cash and I will hop in the truck.";
      return {
        state: s,
        ok: true,
        accepted: false,
        outcome: "counter",
        counterRate: counter,
        worker: cand,
        quote: cand.lastQuote
      };
    }

    // Accepted! Compute morale & loyalty modifiers from offer generosity
    let tier = "fair";
    let morale = 80;
    let loyalty = 65;
    let relBonus = 0;
    let qualBonus = 0;
    if (ratio >= 1.10) {
      tier = "premium";
      morale = 95;
      loyalty = 86;
      relBonus = 6;
      qualBonus = 1.2;
    } else if (ratio < 0.95) {
      tier = "lowball";
      morale = 60;
      loyalty = 44;
      relBonus = -8;
      qualBonus = -2.2;
    }

    const stationId = findOpenStation(s.act2.crew, cand.preferredStation);
    const hiredWorker = {
      id: cand.id,
      name: cand.name,
      archetype: cand.archetype,
      agreedRate: offer,
      askRate: cand.askRate,
      wageTier: tier,
      unitsPerHour: cand.unitsPerHour,
      qualityPct: Number(Math.min(99.8, Math.max(76.0, cand.qualityPct + qualBonus)).toFixed(1)),
      reliabilityPct: Math.min(99, Math.max(55, cand.reliabilityPct + relBonus)),
      stationId: stationId,
      preferredStation: cand.preferredStation,
      morale: morale,
      loyalty: loyalty,
      shiftsWorked: 0,
      w2Converted: false,
      w2Requested: false,
      specialPerk: cand.specialPerk,
      shirtColor: cand.shirtColor,
      hatColor: cand.hatColor
    };

    s.act2.crew.push(hiredWorker);
    cand.status = "hired";
    cand.lastQuote = tier === "premium"
      ? ("$" + offer + "/hr cash? Respect. Point me to the folding table and let us build.")
      : tier === "lowball"
        ? ("Fine, $" + offer + "/hr cash today. Do not expect miracles at that rate.")
        : ("$" + offer + "/hr cash at end of shift works for me. Let us roll.");

    const stObj = GARAGE_STATIONS.find(function (st) { return st.id === stationId; });
    addSimLog(s, "Hired " + hiredWorker.name + " at Home Depot ($" + offer + "/hr, " + tier + ") -> " + (stObj ? stObj.shortName : stationId) + ".");

    return {
      state: s,
      ok: true,
      accepted: true,
      outcome: "hired",
      tier: tier,
      worker: hiredWorker,
      quote: cand.lastQuote
    };
  }

  function assignStation(state, workerId, stationId) {
    const s = ensureAct2State(state);
    const validStation = GARAGE_STATIONS.some(function (st) { return st.id === stationId; });
    if (!validStation) {
      return { state: s, ok: false, reason: "Unknown garage folding-table station." };
    }
    const worker = s.act2.crew.find(function (c) { return c.id === workerId; });
    if (!worker) {
      return { state: s, ok: false, reason: "Worker is not on your active garage crew." };
    }
    const occupant = s.act2.crew.find(function (c) { return c.stationId === stationId && c.id !== workerId; });
    const prevStation = worker.stationId;
    worker.stationId = stationId;
    if (occupant) {
      occupant.stationId = prevStation;
    }
    return { state: s, ok: true, worker: worker, swappedWith: occupant ? occupant.id : null };
  }

  function dismissWorker(state, workerId) {
    const s = ensureAct2State(state);
    const idx = s.act2.crew.findIndex(function (c) { return c.id === workerId; });
    if (idx === -1) return { state: s, ok: false, reason: "Worker not found on active crew." };
    const removed = s.act2.crew.splice(idx, 1)[0];
    const poolEntry = s.act2.dailyPool.find(function (p) { return p.id === workerId; });
    if (poolEntry) {
      poolEntry.status = "available";
      poolEntry.lastQuote = "Finished shift. Available for re-hire.";
    }
    addSimLog(s, "Released " + removed.name + " at shift end (freed folding-table slot).");
    return { state: s, ok: true, dismissed: removed };
  }

  function convertToW2(state, workerId) {
    const s = ensureAct2State(state);
    const worker = s.act2.crew.find(function (c) { return c.id === workerId; });
    if (!worker) return { state: s, ok: false, reason: "Worker not found on active crew." };
    if (worker.w2Converted) return { state: s, ok: false, reason: worker.name + " is already W-2 full-time." };
    const funded = s.act2.closedRounds.length > 0 || s.cash >= 15000;
    if (!funded) {
      return { state: s, ok: false, reason: "Close a funding round or hold $15,000+ cash before putting helpers on W-2 payroll." };
    }
    const signingBonus = 600;
    if (s.cash < signingBonus) {
      return { state: s, ok: false, reason: "Need $600 cash for W-2 onboarding & workers-comp setup." };
    }
    s.cash = Number((s.cash - signingBonus).toFixed(2));
    worker.w2Converted = true;
    worker.w2Requested = false;
    worker.reliabilityPct = 99;
    worker.loyalty = 98;
    worker.morale = 96;
    worker.qualityPct = Number(Math.min(99.6, worker.qualityPct + 1.5).toFixed(1));
    addSimLog(s, "Converted " + worker.name + " from day-labor to W-2 full-time ($600 onboarding, 99% reliability)!");
    return { state: s, ok: true, worker: worker };
  }

  function getCrewProjection(state) {
    const s = ensureAct2State(state);
    const crew = s.act2.crew;
    if (crew.length === 0) {
      return {
        headcount: 0,
        maxStations: MAX_GARAGE_STATIONS,
        dailyWages: 0,
        projectedUnits: 0,
        estScrapRate: 0.05,
        estFpyPct: 95.0,
        packingMultiplier: 1.0,
        hasQcCover: false,
        laborCostPerUnit: 0,
        stationMap: {}
      };
    }

    const stationMap = {};
    let dailyWages = 0;
    let baseUnitFlow = 0;
    let weightedQuality = 0;
    let qualityWeightSum = 0;
    let prepMult = 1.0;
    let packMult = 1.0;
    let qcCatchFactor = 0.0;
    let hasQcCover = false;
    let prepScrapCut = 0.0;

    for (let i = 0; i < crew.length; i++) {
      const w = crew[i];
      stationMap[w.stationId] = w;
      dailyWages += w.agreedRate * SHIFT_HOURS;
      const fitMult = w.stationId === w.preferredStation ? 1.12 : 1.0;

      if (w.stationId === "manual_assembly") {
        baseUnitFlow += w.unitsPerHour * 3.8 * fitMult;
        weightedQuality += w.qualityPct * 2.0;
        qualityWeightSum += 2.0;
      } else if (w.stationId === "prep_deburr") {
        baseUnitFlow += w.unitsPerHour * 1.9 * fitMult;
        prepMult += 0.25 + (w.specialPerk === "table_organizer" ? 0.08 : 0);
        prepScrapCut += 0.015;
        weightedQuality += w.qualityPct * 1.2;
        qualityWeightSum += 1.2;
      } else if (w.stationId === "leak_dyno_qc") {
        baseUnitFlow += w.unitsPerHour * 1.4 * fitMult;
        hasQcCover = true;
        qcCatchFactor = w.specialPerk === "qc_hawk" ? 0.85 : 0.72;
        weightedQuality += Math.min(99.7, w.qualityPct + 1.5) * 2.2;
        qualityWeightSum += 2.2;
      } else if (w.stationId === "pack_ship") {
        baseUnitFlow += w.unitsPerHour * 1.8 * fitMult;
        packMult += w.specialPerk === "double_pack" ? 0.55 : 0.30;
        weightedQuality += w.qualityPct * 1.0;
        qualityWeightSum += 1.0;
      }
    }

    const projectedUnits = Math.max(1, Math.round(baseUnitFlow * prepMult * packMult * 0.78));
    const avgQuality = qualityWeightSum > 0 ? (weightedQuality / qualityWeightSum) : 94.0;
    let rawScrap = Math.max(0.005, (100 - avgQuality) / 100 - prepScrapCut);
    if (hasQcCover) {
      rawScrap = Math.max(0.004, rawScrap * (1 - qcCatchFactor * 0.45));
    }
    const estScrapRate = Number(Math.min(0.24, rawScrap).toFixed(4));
    const estFpyPct = Number(((1 - estScrapRate) * 100).toFixed(1));
    const laborCostPerUnit = projectedUnits > 0 ? Number((dailyWages / projectedUnits).toFixed(2)) : 0;

    return {
      headcount: crew.length,
      maxStations: MAX_GARAGE_STATIONS,
      dailyWages: Number(dailyWages.toFixed(2)),
      projectedUnits: projectedUnits,
      estScrapRate: estScrapRate,
      estFpyPct: estFpyPct,
      packingMultiplier: Number(packMult.toFixed(2)),
      hasQcCover: hasQcCover,
      laborCostPerUnit: laborCostPerUnit,
      stationMap: stationMap
    };
  }

  function runCrewShift(state, options) {
    const opts = options || {};
    const s = ensureAct2State(state);
    if (s.act2.crew.length === 0) {
      return { state: s, ok: false, reason: "Hire at least one helper from the Home Depot Parking Lot first." };
    }
    if (s.rawKits < 1) {
      return { state: s, ok: false, reason: "No raw 20-part kits in garage inventory. Order kits before starting a crew shift." };
    }

    const rng = makeRng(typeof opts.rngSeed === "number" ? opts.rngSeed : ((s.day || 1) * 997 + (s.act2.shiftCount + 1) * 53));
    const events = [];
    const presentCrew = [];
    const noShows = [];

    // 1. 7:00 AM Attendance & Ghosting Check
    for (let i = 0; i < s.act2.crew.length; i++) {
      const w = s.act2.crew[i];
      const forceGhost = opts.forceGhostId && opts.forceGhostId === w.id;
      const roll = rng() * 100;
      const showedUp = !forceGhost && (opts.noGhosting === true || w.w2Converted || roll <= w.reliabilityPct);
      if (showedUp) {
        presentCrew.push(w);
      } else {
        noShows.push(w);
        events.push({
          type: "no_show",
          severity: "warn",
          text: w.name + " ghosted at 7:00 AM (" + w.reliabilityPct + "% reliability). Zero wages paid, but their station sat empty."
        });
      }
    }

    if (presentCrew.length === 0) {
      s.act2.shiftCount += 1;
      const emptyReport = {
        shiftNum: s.act2.shiftCount,
        day: s.day || 1,
        presentNames: [],
        noShowNames: noShows.map(function (n) { return n.name; }),
        wagesPaid: 0,
        kitsConsumed: 0,
        unitsBuilt: 0,
        scrapUnits: 0,
        chargebackUsd: 0,
        fpyPct: 0,
        events: events
      };
      s.act2.lastShiftReport = emptyReport;
      addSimLog(s, "7:00 AM crew no-show! Nobody showed up to the garage today.");
      return { state: s, ok: true, report: emptyReport };
    }

    // 2. Daily Cash Payroll Check & Deduction
    let wagesPaid = 0;
    for (let i = 0; i < presentCrew.length; i++) {
      wagesPaid += presentCrew[i].agreedRate * SHIFT_HOURS;
    }
    wagesPaid = Number(wagesPaid.toFixed(2));
    if (s.cash < wagesPaid) {
      return {
        state: s,
        ok: false,
        reason: "Not enough cash on hand for today's crew payroll ($" + wagesPaid + " needed, $" + Math.round(s.cash) + " in bank)."
      };
    }

    // Temporarily compute projection using only present crew
    const presentState = clone(s);
    presentState.act2.crew = presentCrew;
    const proj = getCrewProjection(presentState);

    const kitsConsumed = Math.min(s.rawKits, proj.projectedUnits);
    let scrapUnits = Math.floor(kitsConsumed * proj.estScrapRate + (rng() * 0.65 * proj.estScrapRate * kitsConsumed));

    // 3. Realistic Garage Hiccups (unsupervised cheap helper cracks a housing boss, or QC catches bad seals)
    const hasLowQualUnsupervised = presentCrew.some(function (w) { return w.qualityPct < 88; }) && !proj.hasQcCover;
    if (hasLowQualUnsupervised && kitsConsumed >= 3 && (opts.forceHiccup || rng() < 0.45)) {
      scrapUnits += 1;
      const culprit = presentCrew.find(function (w) { return w.qualityPct < 88; });
      events.push({
        type: "over_torque",
        severity: "danger",
        text: culprit.name + " over-torqued an M6 cover bolt and cracked a 6061-T6 housing boss (+1 scrap). Put a QC tester on Leak Check!"
      });
    }

    let chargebackUsd = 0;
    if (!proj.hasQcCover && scrapUnits > 0 && rng() < 0.25) {
      chargebackUsd = 145;
      events.push({
        type: "qc_warning",
        severity: "warn",
        text: "Without a Benchtop Leak & Dyno Check helper, a pinched O-ring risked OEM rework ($145 rework/sorting cost)."
      });
    } else if (proj.hasQcCover) {
      const qcHelper = presentCrew.find(function (w) { return w.stationId === "leak_dyno_qc"; });
      events.push({
        type: "qc_pass",
        severity: "good",
        text: (qcHelper ? qcHelper.name : "QC bench") + " pressure-tested every housing at 2.0 bar. Zero escaped defects to Meridian Auto."
      });
    }

    scrapUnits = Math.min(Math.max(0, kitsConsumed - 1), scrapUnits);
    const unitsBuilt = Math.max(1, kitsConsumed - scrapUnits);

    // 4. Apply Real Economic & Inventory Updates into sim.js state
    s.cash = Number((s.cash - wagesPaid - chargebackUsd).toFixed(2));
    s.rawKits -= kitsConsumed;
    s.finishedUnits += unitsBuilt;
    s.totalBuilt += unitsBuilt;
    s.totalScrap += scrapUnits;
    if (proj.hasQcCover) {
      s.cpk = Math.min(1.92, Number(Math.max(s.cpk || 1.48, 1.66).toFixed(2)));
    }

    // 5. Update Crew Experience, Loyalty & W-2 Full-Time Requests
    for (let i = 0; i < presentCrew.length; i++) {
      const target = s.act2.crew.find(function (c) { return c.id === presentCrew[i].id; });
      if (target) {
        target.shiftsWorked += 1;
        target.loyalty = Math.min(100, target.loyalty + (target.wageTier === "lowball" ? 2 : 6));
        if (!target.w2Converted && !target.w2Requested && target.shiftsWorked >= 2 && target.loyalty >= 75) {
          target.w2Requested = true;
          events.push({
            type: "w2_ask",
            severity: "info",
            text: target.name + " asked after shift: 'Once your funding closes, can you put me on W-2 full-time?'"
          });
        }
      }
    }

    s.act2.shiftCount += 1;
    s.act2.totalCrewUnits += unitsBuilt;
    s.act2.totalCrewScrap += scrapUnits;
    s.act2.totalWagesPaid = Number((s.act2.totalWagesPaid + wagesPaid).toFixed(2));

    const shiftFpy = Number(((unitsBuilt / Math.max(1, kitsConsumed)) * 100).toFixed(1));
    const report = {
      shiftNum: s.act2.shiftCount,
      day: s.day || 1,
      presentNames: presentCrew.map(function (w) { return w.name; }),
      noShowNames: noShows.map(function (w) { return w.name; }),
      wagesPaid: wagesPaid,
      kitsConsumed: kitsConsumed,
      unitsBuilt: unitsBuilt,
      scrapUnits: scrapUnits,
      chargebackUsd: chargebackUsd,
      fpyPct: shiftFpy,
      events: events
    };
    s.act2.lastShiftReport = report;
    s.act2.shiftHistory.unshift(report);
    if (s.act2.shiftHistory.length > 8) s.act2.shiftHistory.length = 8;

    addSimLog(s, "Garage crew shift #" + report.shiftNum + ": built " + unitsBuilt + " ThermoLock-82 units (" + scrapUnits + " scrap, FPY " + shiftFpy + "%, wages $" + wagesPaid + ").");

    return { state: s, ok: true, report: report };
  }

  // ===================== PART 1B: Live Pitch Deck Metrics & Startup Fundraising =====================

  function buildPitchMetrics(state) {
    const s = ensureAct2State(state);
    const fin = SIM.getFinancialSummary(s);
    const qual = SIM.getQualityMetrics(s);
    const crewProj = getCrewProjection(s);

    const activeGenObj = SIM.PRODUCT_GENERATIONS.find(function (g) { return g.gen === s.activeGen; }) || SIM.PRODUCT_GENERATIONS[0];
    const mktMult = SIM.getMarketingPriceMultiplier(s);
    const aspUsd = s.activeContract
      ? s.activeContract.unitPrice
      : Math.round(activeGenObj.oemAsp * mktMult);

    // BOM kit cost (blended realistic garage bulk rate vs live sim kit cost)
    const smallLotBomUsd = SIM.getKitUnitCost(s, 12);
    const bulkBomUsd = SIM.getKitUnitCost(s, 25);
    const bomUnitCostUsd = s.rawKits >= 15 || s.totalBuilt >= 10 ? bulkBomUsd : Math.round((smallLotBomUsd + bulkBomUsd) * 0.5);

    // Direct manual labor per unit from live Home Depot crew (or solo garage benchmark $16/u)
    const directLaborUnitUsd = crewProj.headcount > 0 && crewProj.laborCostPerUnit > 0
      ? Math.min(34, Math.round(crewProj.laborCostPerUnit))
      : 16;

    const manualCogsUsd = Number((bomUnitCostUsd + directLaborUnitUsd).toFixed(2));
    const contributionMarginUsd = Number((aspUsd - manualCogsUsd).toFixed(2));
    const grossMarginPct = aspUsd > 0 ? Number((((aspUsd - manualCogsUsd) / aspUsd) * 100).toFixed(1)) : 0;
    const scaleGrossMarginPct = aspUsd > 0 ? Number((((aspUsd - PROJECTED_CNC_COGS_USD) / aspUsd) * 100).toFixed(1)) : 0;

    // Shipped, Backlog & Revenue
    const unitsShipped = s.totalShipped || 0;
    const unitsBuilt = s.totalBuilt || 0;
    const totalScrap = s.totalScrap || 0;
    const backlogUnits = s.activeContract ? Math.max(0, s.activeContract.qty - s.activeContract.shipped) : 0;
    const backlogValueUsd = s.activeContract ? Math.round(backlogUnits * s.activeContract.unitPrice) : 0;

    const trailing30dRevenueUsd = Math.round(unitsShipped * aspUsd);
    const activeVelocityPerDay = crewProj.projectedUnits > 0
      ? Math.min(crewProj.projectedUnits, 25)
      : (unitsShipped > 0 ? Math.max(1, unitsShipped / Math.max(1, (s.day || 1))) : 0);
    const annualizedRunRateUsd = unitsShipped > 0 || s.activeContract
      ? Math.round(Math.max(trailing30dRevenueUsd * 12, (unitsShipped + backlogUnits) * aspUsd * 6))
      : 0;

    // Quality: FPY %, On-Time Delivery %, PPM Defect Rate
    const totalAttempted = unitsBuilt + totalScrap;
    const fpyPct = totalAttempted > 0
      ? Number(((unitsBuilt / totalAttempted) * 100).toFixed(1))
      : (s.dyno && s.dyno.completed ? 98.0 : 0.0);

    const onTimeDeliveryPct = unitsShipped > 0
      ? (s.activeContract && s.day > s.activeContract.dueDay ? 84.0 : 100.0)
      : 0.0;

    const effectiveCpk = Number(Math.max(qual.cpk, s.cpk || 1.42).toFixed(2));
    const basePpm = effectiveCpk >= 1.67 ? 32 : effectiveCpk >= 1.55 ? 68 : qual.ppm;
    const ppmDefectRate = totalAttempted > 0
      ? Math.max(basePpm, Math.round((totalScrap / totalAttempted) * 1000000 * 0.04))
      : basePpm;

    // Cash, Net-30 AR, Burn & Runway
    const cashOnHandUsd = Number(s.cash.toFixed(2));
    const pendingArUsd = fin.pendingAR;
    const totalDebtUsd = fin.totalDebt;
    const dailyCrewBurn = crewProj.dailyWages;
    const dailyBurnUsd = Number((fin.dailyBurn + dailyCrewBurn).toFixed(2));
    const runwayDays = dailyBurnUsd > 0 ? Math.max(0, Math.floor(cashOnHandUsd / dailyBurnUsd)) : 999;

    // Customer concentration (Meridian dominance early on)
    const nonMeridianDone = (s.completedContracts || []).some(function (id) { return id.indexOf("meridian") === -1; });
    const customerConcentrationPct = unitsShipped === 0 && !s.activeContract
      ? 0
      : nonMeridianDone ? 62 : 100;

    // Investor Readiness Score (0-100) driven strictly by live sim traction
    let readiness = 5;
    if (s.dyno && s.dyno.completed) readiness += 15;
    if (s.activeContract || (s.completedContracts && s.completedContracts.length > 0)) readiness += 16;
    if (unitsShipped >= 1) readiness += 12;
    if (unitsShipped >= 12) readiness += 18;
    if (unitsShipped >= 40) readiness += 8;
    if (fpyPct >= 95) readiness += 12;
    else if (fpyPct >= 90) readiness += 6;
    if (grossMarginPct >= 40) readiness += 10;
    else if (grossMarginPct >= 30) readiness += 5;
    if (crewProj.headcount >= 2) readiness += 6;
    if (runwayDays >= 15) readiness += 4;
    const readinessScore = Math.max(0, Math.min(100, Math.round(readiness)));

    // Pre-Money Valuation Band driven directly by traction & readiness
    const baseVal = 250000 + readinessScore * 16500 + unitsShipped * 14000 + (s.completedContracts.length * 160000);
    const preMoneyLowUsd = Math.round((baseVal * 0.82) / 10000) * 10000;
    const preMoneyHighUsd = Math.round((baseVal * 1.18) / 10000) * 10000;
    const preMoneyMidUsd = Math.round((preMoneyLowUsd + preMoneyHighUsd) / 2);

    return {
      unitsShipped: unitsShipped,
      unitsBuilt: unitsBuilt,
      finishedInventory: s.finishedUnits || 0,
      rawKits: s.rawKits || 0,
      backlogUnits: backlogUnits,
      backlogValueUsd: backlogValueUsd,
      hasSignedPoOrShipped: (s.activeContract || (s.completedContracts && s.completedContracts.length > 0) || unitsShipped > 0) ? 1 : 0,
      dynoVerified: (s.dyno && s.dyno.completed) ? 1 : 0,
      aspUsd: aspUsd,
      smallLotBomUsd: smallLotBomUsd,
      bulkBomUsd: bulkBomUsd,
      bomUnitCostUsd: bomUnitCostUsd,
      directLaborUnitUsd: directLaborUnitUsd,
      manualCogsUsd: manualCogsUsd,
      projectedCncCogsUsd: PROJECTED_CNC_COGS_USD,
      contributionMarginUsd: contributionMarginUsd,
      grossMarginPct: grossMarginPct,
      scaleGrossMarginPct: scaleGrossMarginPct,
      trailing30dRevenueUsd: trailing30dRevenueUsd,
      annualizedRunRateUsd: annualizedRunRateUsd,
      activeVelocityPerDay: Number(activeVelocityPerDay.toFixed(1)),
      fpyPct: fpyPct,
      onTimeDeliveryPct: onTimeDeliveryPct,
      ppmDefectRate: ppmDefectRate,
      cpk: effectiveCpk,
      cashOnHandUsd: cashOnHandUsd,
      pendingArUsd: pendingArUsd,
      totalDebtUsd: totalDebtUsd,
      dailyBurnUsd: dailyBurnUsd,
      dailyCrewWagesUsd: dailyCrewBurn,
      runwayDays: runwayDays,
      customerConcentrationPct: customerConcentrationPct,
      readinessScore: readinessScore,
      preMoneyLowUsd: preMoneyLowUsd,
      preMoneyHighUsd: preMoneyHighUsd,
      preMoneyMidUsd: preMoneyMidUsd,
      capTable: clone(s.act2.capTable),
      act3FactoryLeaseUnlocked: !!s.act2.act3FactoryLeaseUnlocked,
      act3FactoryLeaseSigned: !!s.act2.act3FactoryLeaseSigned
    };
  }

  function startPitch(state, investorId) {
    const s = ensureAct2State(state);
    const inv = INVESTORS.find(function (x) { return x.id === investorId; });
    if (!inv) return { state: s, ok: false, reason: "Unknown funding source." };
    if (s.act2.closedRounds.some(function (r) { return r.investorId === investorId; })) {
      return { state: s, ok: false, reason: "You have already closed a round with " + inv.name + "." };
    }

    const metrics = buildPitchMetrics(s);

    // Base starting conviction reflects actual live business traction!
    let startConviction = 36;
    if (metrics.readinessScore >= inv.minReadiness) {
      startConviction = Math.min(54, 38 + Math.round((metrics.readinessScore - inv.minReadiness) * 0.45));
    } else {
      startConviction = Math.max(14, 34 - Math.round((inv.minReadiness - metrics.readinessScore) * 0.65));
    }
    if (inv.id === "motor_city_vc" && metrics.unitsShipped === 0) {
      startConviction = Math.min(startConviction, 18);
    }

    const openingNote = metrics.unitsShipped === 0 && inv.id === "motor_city_vc"
      ? "Partner raises an eyebrow: 'Zero shipped units so far? You have four questions to prove this is not another garage science fair.'"
      : metrics.readinessScore >= inv.minReadiness
        ? ("Reviewed your live ledger (Readiness " + metrics.readinessScore + "/100). Walk us through the numbers.")
        : ("Your traction (Readiness " + metrics.readinessScore + "/100) is below our usual " + inv.minReadiness + " bar, so every answer needs sharp proof.");

    s.act2.pitchSession = {
      investorId: inv.id,
      investorName: inv.name,
      investorType: inv.type,
      roundIndex: 0,
      totalRounds: inv.questions.length,
      conviction: startConviction,
      status: "grilling", // grilling | term_sheet | passed | walked | closed
      openingNote: openingNote,
      transcript: [],
      termSheet: null
    };

    return {
      state: s,
      ok: true,
      session: s.act2.pitchSession,
      question: inv.questions[0],
      metrics: metrics
    };
  }

  function buildInitialTermSheet(inv, metrics, conviction) {
    const leverage = Math.max(0, Math.min(1, (conviction - CONVICTION_TERM_SHEET_MIN) / 35));
    if (inv.type === "debt") {
      const apr = Number((inv.aprPct - leverage * 0.8).toFixed(2));
      return {
        instrument: inv.instrument,
        checkSize: inv.checkSize,
        equityPct: 0,
        valuationCap: 0,
        aprPct: apr,
        dailyPayment: inv.dailyPayment,
        rebatePerUnit: 0,
        rebateUnits: 0,
        tranches: "100% wired at closing (Personal Guarantee + CNC Lien)",
        patience: 3,
        maxPatience: 3,
        negotiationNotes: ["Initial SBA 7(a) commitment letter issued at " + apr + "% APR, 0% equity dilution."]
      };
    }
    if (inv.type === "oem_advance") {
      const rebate = Math.max(inv.minRebatePerUnit, Math.round(inv.rebatePerUnit - leverage * 2));
      return {
        instrument: inv.instrument,
        checkSize: inv.checkSize,
        equityPct: 0,
        valuationCap: 0,
        aprPct: 0,
        dailyPayment: 0,
        rebatePerUnit: rebate,
        rebateUnits: Math.round(inv.checkSize / rebate),
        tranches: "60% upon signing / 40% upon Flex Bay lease execution",
        patience: 3,
        maxPatience: 3,
        negotiationNotes: ["Meridian Auto treasury approved $" + inv.checkSize.toLocaleString() + " advance repaid at $" + rebate + "/unit (0% equity)."]
      };
    }

    // Equity round (Uncle Ray / Great Lakes Angels / Motor City VC)
    const equityPct = Number((inv.baseEquityPct - leverage * ((inv.baseEquityPct - inv.minEquityPct) * 0.7)).toFixed(1));
    const impliedPost = Math.round((inv.checkSize / (equityPct / 100)) / 10000) * 10000;
    const valuationCap = Math.max(inv.baseValuationCap * 0.85, impliedPost - inv.checkSize);
    return {
      instrument: inv.instrument,
      checkSize: inv.checkSize,
      equityPct: equityPct,
      valuationCap: Math.round(valuationCap / 10000) * 10000,
      aprPct: 0,
      dailyPayment: 0,
      rebatePerUnit: 0,
      rebateUnits: 0,
      tranches: inv.id === "motor_city_vc" ? "Single wire at Seed close (1 Board Observer seat)" : "Single wire on SAFE execution (Standard pro-rata)",
      patience: 3,
      maxPatience: 3,
      negotiationNotes: [inv.shortName + " issued a live term sheet: $" + inv.checkSize.toLocaleString() + " for " + equityPct + "% equity."]
    };
  }

  function answerQuestion(state, choiceIndex) {
    const s = ensureAct2State(state);
    const sess = s.act2.pitchSession;
    if (!sess || sess.status !== "grilling") {
      return { state: s, ok: false, reason: "No active investor grilling session." };
    }
    const inv = INVESTORS.find(function (x) { return x.id === sess.investorId; });
    const q = inv.questions[sess.roundIndex];
    if (!q || !q.options[choiceIndex]) {
      return { state: s, ok: false, reason: "Invalid answer option." };
    }

    const opt = q.options[choiceIndex];
    const metrics = buildPitchMetrics(s);

    let delta = 0;
    let reply = "";
    let verdictTag = "SOLID";
    let proofPassed = true;

    if (opt.kind === "metric_proof") {
      const actualVal = Number(metrics[opt.metricKey] || 0);
      proofPassed = actualVal >= opt.threshold;
      delta = proofPassed ? opt.passDelta : opt.failDelta;
      reply = proofPassed ? opt.passReply : opt.failReply;
      verdictTag = proofPassed ? "AUDITED PROOF" : "DD FAILED";
    } else if (opt.kind === "bluff") {
      delta = opt.delta;
      reply = opt.reply;
      verdictTag = "CAUGHT BLUFFING";
      proofPassed = false;
    } else {
      delta = opt.delta;
      reply = opt.reply;
      verdictTag = "DISCIPLINED";
    }

    sess.conviction = Math.max(0, Math.min(100, sess.conviction + delta));
    sess.transcript.push({
      round: sess.roundIndex + 1,
      topic: q.topic,
      question: q.prompt,
      chosenLabel: opt.label,
      verdictTag: verdictTag,
      delta: delta,
      reply: reply,
      proofPassed: proofPassed
    });

    sess.roundIndex += 1;

    if (sess.roundIndex >= inv.questions.length) {
      if (sess.conviction >= CONVICTION_TERM_SHEET_MIN) {
        sess.status = "term_sheet";
        sess.termSheet = buildInitialTermSheet(inv, metrics, sess.conviction);
        addSimLog(s, inv.name + " issued a Term Sheet (Conviction " + sess.conviction + "/100)!");
      } else {
        sess.status = "passed";
        addSimLog(s, inv.name + " passed after pitch grilling (Conviction " + sess.conviction + "/100, needed 65+).");
      }
    }

    return {
      state: s,
      ok: true,
      session: sess,
      lastEntry: sess.transcript[sess.transcript.length - 1],
      nextQuestion: sess.status === "grilling" ? inv.questions[sess.roundIndex] : null,
      metrics: metrics
    };
  }

  function negotiateTermSheet(state, counterProposal) {
    const s = ensureAct2State(state);
    const sess = s.act2.pitchSession;
    if (!sess || sess.status !== "term_sheet" || !sess.termSheet) {
      return { state: s, ok: false, reason: "No active term sheet to negotiate." };
    }
    const inv = INVESTORS.find(function (x) { return x.id === sess.investorId; });
    const ts = sess.termSheet;
    const prop = counterProposal || {};

    const leverage = Math.max(0, Math.min(1, (sess.conviction - CONVICTION_TERM_SHEET_MIN) / 35));
    const reqCheck = typeof prop.checkSize === "number" ? Math.round(prop.checkSize) : ts.checkSize;

    // Check size bounds
    if (reqCheck > inv.maxCheck * 1.15 || reqCheck < inv.minCheck * 0.7) {
      ts.patience -= 1;
      if (ts.patience <= 0) {
        sess.status = "walked";
        ts.negotiationNotes.unshift(inv.shortName + " pulled the term sheet: check size ask was way outside mandate.");
        addSimLog(s, inv.name + " pulled their term sheet during negotiation.");
        return { state: s, ok: true, outcome: "walked", session: sess };
      }
      ts.negotiationNotes.unshift("Our fund mandate tops out at $" + inv.maxCheck.toLocaleString() + ". Keep the check inside mandate (" + ts.patience + " patience left).");
      return { state: s, ok: true, outcome: "rejected", session: sess };
    }

    if (inv.type === "debt") {
      const reqApr = typeof prop.aprPct === "number" ? Number(prop.aprPct) : ts.aprPct;
      const floorApr = Number((inv.minAprPct + (1 - leverage) * 0.5).toFixed(2));
      if (reqApr < floorApr - 0.8) {
        ts.patience -= 2;
      } else if (reqApr < floorApr) {
        ts.patience -= 1;
      }
      if (ts.patience <= 0) {
        sess.status = "walked";
        ts.negotiationNotes.unshift("Credit committee withdrew the loan offer after aggressive rate pushback.");
        return { state: s, ok: true, outcome: "walked", session: sess };
      }
      const newApr = Math.max(floorApr, Math.min(inv.maxAprPct, Number(((ts.aprPct + reqApr) / 2).toFixed(2))));
      const clampedCheck = Math.max(inv.minCheck, Math.min(inv.maxCheck, reqCheck));
      ts.checkSize = clampedCheck;
      ts.aprPct = newApr;
      ts.dailyPayment = Math.round(inv.dailyPayment * (clampedCheck / inv.checkSize));
      ts.negotiationNotes.unshift("Bank updated loan commitment: $" + ts.checkSize.toLocaleString() + " at " + ts.aprPct + "% APR ($" + ts.dailyPayment + "/day).");
      return { state: s, ok: true, outcome: "accepted", session: sess };
    }

    if (inv.type === "oem_advance") {
      const reqRebate = typeof prop.rebatePerUnit === "number" ? Math.round(prop.rebatePerUnit) : ts.rebatePerUnit;
      const floorRebate = Math.max(inv.minRebatePerUnit, Math.round(inv.rebatePerUnit - 2 - leverage * 2));
      if (reqRebate < floorRebate - 2) ts.patience -= 2;
      else if (reqRebate < floorRebate) ts.patience -= 1;
      if (ts.patience <= 0) {
        sess.status = "walked";
        ts.negotiationNotes.unshift("Arthur Vance pulled the tooling advance: 'We will stick to standard Net-30 POs.'");
        return { state: s, ok: true, outcome: "walked", session: sess };
      }
      const clampedCheck = Math.max(inv.minCheck, Math.min(inv.maxCheck, reqCheck));
      const newRebate = Math.max(floorRebate, Math.min(inv.maxRebatePerUnit, reqRebate));
      ts.checkSize = clampedCheck;
      ts.rebatePerUnit = newRebate;
      ts.rebateUnits = Math.round(clampedCheck / newRebate);
      ts.negotiationNotes.unshift("Meridian revised tooling deposit: $" + ts.checkSize.toLocaleString() + " repaid at $" + ts.rebatePerUnit + "/unit across " + ts.rebateUnits.toLocaleString() + " valves.");
      return { state: s, ok: true, outcome: "accepted", session: sess };
    }

    // Equity negotiation: founder counters on lower equity % or higher check
    const reqEquity = typeof prop.equityPct === "number" ? Number(prop.equityPct) : ts.equityPct;
    const minAcceptableEquity = Number((inv.minEquityPct + (1 - leverage) * ((inv.baseEquityPct - inv.minEquityPct) * 0.45)).toFixed(1));

    // Greedy ask below investor floor risks immediate walk-away
    if (reqEquity < minAcceptableEquity - 3.5) {
      ts.patience = 0;
      sess.status = "walked";
      ts.negotiationNotes.unshift(inv.shortName + " walked away! Asking for " + reqEquity + "% equity was far too greedy for current traction.");
      addSimLog(s, inv.name + " walked away from term sheet after aggressive " + reqEquity + "% equity counter.");
      return { state: s, ok: true, outcome: "walked", session: sess };
    }

    if (reqEquity < minAcceptableEquity) {
      ts.patience -= 1;
      if (ts.patience <= 0) {
        sess.status = "walked";
        ts.negotiationNotes.unshift(inv.shortName + " ran out of patience and pulled the term sheet.");
        addSimLog(s, inv.name + " withdrew their term sheet after patience ran out.");
        return { state: s, ok: true, outcome: "walked", session: sess };
      }
      const compromiseEq = Number(((ts.equityPct + minAcceptableEquity) / 2).toFixed(1));
      ts.equityPct = Math.max(minAcceptableEquity, compromiseEq);
      ts.checkSize = Math.max(inv.minCheck, Math.min(inv.maxCheck, reqCheck));
      ts.valuationCap = Math.round(((ts.checkSize / (ts.equityPct / 100)) - ts.checkSize) / 10000) * 10000;
      ts.negotiationNotes.unshift("Too aggressive at " + reqEquity + "%. We can meet at " + ts.equityPct + "% for $" + ts.checkSize.toLocaleString() + " (" + ts.patience + " patience left).");
      return { state: s, ok: true, outcome: "countered", session: sess };
    }

    // Reasonable counter accepted!
    const clampedCheck = Math.max(inv.minCheck, Math.min(inv.maxCheck, reqCheck));
    const clampedEq = Number(Math.max(minAcceptableEquity, Math.min(inv.maxEquityPct, reqEquity)).toFixed(1));
    ts.checkSize = clampedCheck;
    ts.equityPct = clampedEq;
    ts.valuationCap = Math.round(((clampedCheck / (clampedEq / 100)) - clampedCheck) / 10000) * 10000;
    ts.negotiationNotes.unshift("Deal! Revised term sheet: $" + ts.checkSize.toLocaleString() + " for " + ts.equityPct + "% equity ($" + ts.valuationCap.toLocaleString() + " pre-money cap).");
    return { state: s, ok: true, outcome: "accepted", session: sess };
  }

  function closeRound(state) {
    const s = ensureAct2State(state);
    const sess = s.act2.pitchSession;
    if (!sess || sess.status !== "term_sheet" || !sess.termSheet) {
      return { state: s, ok: false, reason: "No signed term sheet ready to close." };
    }
    const inv = INVESTORS.find(function (x) { return x.id === sess.investorId; });
    const ts = sess.termSheet;

    // Wire funds directly into real sim.js cash!
    s.cash = Number((s.cash + ts.checkSize).toFixed(2));
    s.reputation = (s.reputation || 10) + (inv.id === "motor_city_vc" ? 35 : inv.id === "great_lakes_angels" ? 24 : 15);

    // Update Cap Table & Debt tracking
    const ct = s.act2.capTable;
    ct.totalRaisedUsd = Math.round(ct.totalRaisedUsd + ts.checkSize);

    if (inv.type === "debt") {
      ct.totalDebtRaisedUsd = Math.round(ct.totalDebtRaisedUsd + ts.checkSize);
      if (!Array.isArray(s.loans)) s.loans = [];
      s.loans.push({
        id: "act2_" + inv.id + "_" + (s.day || 1),
        name: inv.name,
        balance: ts.checkSize,
        dailyPayment: ts.dailyPayment,
        aprPct: ts.aprPct
      });
    } else if (inv.type === "oem_advance") {
      ct.oemAdvanceRaisedUsd = Math.round(ct.oemAdvanceRaisedUsd + ts.checkSize);
      ct.oemRebatePerUnit = ts.rebatePerUnit;
      ct.oemRebateUnitsLeft += ts.rebateUnits;
    } else {
      // Equity dilution
      ct.totalEquityRaisedUsd = Math.round(ct.totalEquityRaisedUsd + ts.checkSize);
      ct.investorHolders.push({
        investorId: inv.id,
        name: inv.shortName,
        equityPct: ts.equityPct,
        investedUsd: ts.checkSize,
        valuationCap: ts.valuationCap
      });
      let sumInv = 0;
      for (let i = 0; i < ct.investorHolders.length; i++) sumInv += ct.investorHolders[i].equityPct;
      ct.totalInvestorPct = Number(Math.min(85, sumInv).toFixed(1));
      ct.founderPct = Number(Math.max(15, 100 - ct.totalInvestorPct).toFixed(1));
    }

    const closedRecord = {
      investorId: inv.id,
      name: inv.name,
      type: inv.type,
      checkSize: ts.checkSize,
      equityPct: ts.equityPct,
      valuationCap: ts.valuationCap,
      aprPct: ts.aprPct,
      rebatePerUnit: ts.rebatePerUnit,
      rebateUnits: ts.rebateUnits,
      closedDay: s.day || 1
    };
    s.act2.closedRounds.push(closedRecord);
    sess.status = "closed";

    // Unlock Act 3 Industrial Factory Lease once seed/working capital is secured!
    if (ct.totalRaisedUsd >= 25000 || s.cash >= 15000) {
      s.act2.act3FactoryLeaseUnlocked = true;
    }

    addSimLog(s, "WIRED $" + ts.checkSize.toLocaleString() + " from " + inv.name + " (" + (ts.equityPct > 0 ? (ts.equityPct + "% equity, Founder owns " + ct.founderPct + "%") : "0% equity dilution") + "). Act 3 Industrial Factory Lease unlocked!");

    return {
      state: s,
      ok: true,
      closedRound: closedRecord,
      capTable: clone(ct),
      act3FactoryLeaseUnlocked: s.act2.act3FactoryLeaseUnlocked
    };
  }

  function abandonPitch(state) {
    const s = ensureAct2State(state);
    s.act2.pitchSession = null;
    return { state: s, ok: true };
  }

  function unlockAct3FactoryLease(state) {
    const s = ensureAct2State(state);
    if (!s.act2.act3FactoryLeaseUnlocked) {
      return { state: s, ok: false, reason: "Close an Act 2 funding round first to unlock the Industrial Factory Lease." };
    }
    const leaseCost = 12000;
    if (s.cash < leaseCost) {
      return { state: s, ok: false, reason: "Need $12,000 cash for industrial flex-bay deposit & 3-phase power drop." };
    }
    if (!s.act2.act3FactoryLeaseSigned) {
      s.cash = Number((s.cash - leaseCost).toFixed(2));
      s.act2.act3FactoryLeaseSigned = true;
      if (s.stage < 2) s.stage = 2;
      s.reputation = (s.reputation || 10) + 40;
      addSimLog(s, "SIGNED ACT 3 INDUSTRIAL FACTORY LEASE (2,500 sq ft Flex Bay, $12,000 deposit)! Welcome to the Factory Floor.");
    }
    return { state: s, ok: true, stage: s.stage };
  }

  return {
    MAX_GARAGE_STATIONS,
    SHIFT_HOURS,
    PROJECTED_CNC_COGS_USD,
    CONVICTION_TERM_SHEET_MIN,
    GARAGE_STATIONS,
    DAY_LABOR_ROSTER,
    INVESTORS,
    ensureAct2State,
    depotPool,
    refreshDepotPool,
    negotiateWorker,
    assignStation,
    dismissWorker,
    convertToW2,
    getCrewProjection,
    runCrewShift,
    buildPitchMetrics,
    startPitch,
    answerQuestion,
    negotiateTermSheet,
    closeRound,
    abandonPitch,
    unlockAct3FactoryLease
  };
});
