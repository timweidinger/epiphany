# Character interviews

You can walk up to any character, press `E`, and ask questions. Every question and answer is written in advance and recorded as audio. The game never calls an AI model at runtime.

## What the player does

1. Walk up to a character and look at them. The prompt reads `E Talk to <name>`.
2. Press `E`. The camera frames the character, the character turns to face you and greets you.
3. A question list opens at the lower right, clear of the character's face (at the bottom on a portrait phone): a row of topic icons and at most 6 short questions for the selected topic. Hover or focus a question to read the longer wording in a tooltip.
4. Pick a question with the mouse or keys `1` to `6`. `Tab` changes topic. The character answers aloud with a subtitle line.
5. Some answers unlock follow-up questions. A follow-up shows at the top of the list.
6. `Make an offer` opens the existing wage negotiation. `Esc` ends the conversation.
7. `N` opens the notes panel: what you confirmed, what the character claimed, and your impressions.

Each question costs 2 to 5 game minutes. At the lot the clock starts at 6:30 AM. Other trucks hire the same people, so each candidate leaves at a hidden time. Interviewing everyone means the strongest candidates are gone before you reach them.

Asking nothing is allowed. You then hire blind: the negotiation card shows `Unknown` for output, quality, reliability and best station until you learn them from an interview or from a worked shift.

## Who you can talk to

| Group | Ids | Where | Size |
|---|---|---|---|
| Day laborers | `carlos_m`, `devon_r`, `hector_v`, `toby_k`, `marek_p`, `elena_s`, `big_ray`, `jules_d` | Lot, 6:30 AM | Major: 12 to 20 questions each |
| Hired crew | The same ids after hiring | Garage and factory | Check-ins: 4 to 6 questions each |
| Investors | `inv_technical_partner`, `inv_lead_partner`, `inv_financial_associate` | Boardroom, before the pitch | Major |
| Buyer | `arthur_vance` | Garage wall phone | Minor: 6 to 10 questions |
| Factory job candidates | The 18 ids in `org_hiring.js` | Hiring screen | Minor |

## Hidden traits and variants

Each character has hidden true values. For a day laborer these are `unitsPerHour`, `qualityPct`, `reliabilityPct`, `minAcceptRatio`, `walkOffRatio`, `preferredStation` and `leavesAtMin`.

Each character has 2 or 3 authored variants. A variant is a full set of true values plus the answers that differ. A new game picks one variant per character from the playthrough seed, so the best hire differs between playthroughs. The first variant of each character matches the values the game used before interviews existed.

The traits are always true. The interview only reveals them. A candidate can oversell, dodge, or contradict their work history, and a follow-up question exposes it.

## Notes

Every answer can add notes for that character:

- `fact`: confirmed. The true value is now shown on the negotiation card.
- `claim`: the character said it, and it is unverified. The claimed value is shown as claimed.
- `impression`: a plain-words read on manner, motive or a red flag.

A later answer can confirm a claim (it becomes a fact and takes its `fact_text` wording) or contradict it (the claim is marked "Did not hold up").

## How answers change outcomes

| Outcome | Mechanism |
|---|---|
| Real performance | The variant's true values replace the roster values when the daily pool is built. |
| Wage accepted | `rapport` (from personal and respectful questions) and `leverage` (from exposing an oversell, or learning the wage floor) lower the minimum rate the candidate accepts. Insulting questions raise it. |
| Role fit | The variant sets `preferredStation`. A worker at the preferred station already produces 12 percent more. Learning it lets you assign correctly. |
| Lot timing | Question minutes advance the lot clock. A candidate whose `leavesAtMin` has passed is gone for the day. |
| Pitch | Each investor variant has one top priority and one main objection. Learning them raises starting conviction and marks which pitch answer addresses the objection. |
| Buyer | Learning what Meridian Auto measures on the pilot order adds a note that names the quality gate to hit. |

## Data format

One file per character: `interviews_data/<character_id>.json`.

```json
{
  "id": "carlos_m",
  "name": "Carlos M.",
  "kind": "day_laborer",
  "voice_brief": "Who this person is and how they speak, for casting.",
  "topics": [{ "id": "work", "label": "Work history", "icon": "briefcase" }],
  "greeting": { "line": "carlos_m.greet", "text": "Morning.", "delivery": "even" },
  "questions": [
    {
      "id": "past_shops",
      "topic": "work",
      "ask": "Where have you worked?",
      "detail": "Ask which shops he worked in and for how long.",
      "minutes": 3,
      "requires": { "asked": [], "flags": [], "not_flags": [] },
      "answers": [
        {
          "when": { "variant": ["steady"], "flags": [] },
          "line": "carlos_m.past_shops.a",
          "text": "The spoken answer.",
          "delivery": "A short direction for the voice actor.",
          "sets": ["flag_name"],
          "rapport": 0,
          "leverage": 0,
          "notes": [{ "kind": "claim", "key": "tenure", "text": "Says 31 years in die shops.", "fact_text": "31 years in die shops." }],
          "claims": { "qualityPct": 98 },
          "reveals": ["reliabilityPct"],
          "confirms": ["tenure"],
          "contradicts": []
        }
      ]
    }
  ]
}
```

Rules that the tests enforce:

- Every question has at least one answer, and for every variant exactly one answer is selected (the first whose `when` matches).
- Every answer has a unique `line` id, made of lowercase letters, digits, `_` and `.`, starting with the character id.
- Every follow-up is reachable: some sequence of questions sets the flags it requires, in every variant where it has an answer.
- Every `when.variant`, `reveals`, `claims`, `confirms` and `contradicts` entry names something that exists.
- No topic shows more than 6 questions at once.

The variant tables (true values and weights) live in `interviews.js`, because the pool builder needs them before any data file loads.

## Voice

`node tools/interviews/export_voice_scripts.mjs` writes `tools/audio/interview_scripts/<character_id>.json` (character id, line id, text, delivery note) for the voice recording. Clips are read from `audio/interviews/<character_id>/<line_id>.mp3`. A clip loads when its line is spoken. If a clip is missing, the subtitle shows for a duration computed from the text length.

Only character answers are voiced. The player's questions are text.

## Speech motion

While a line plays, `interviews_ui.js` calls `driveSpeech(actor, amplitude, dt)` each frame. It looks up the jaw, eye and eyelid nodes by name once per actor. If they exist it drives them from the live voice loudness, with blinks. If they do not exist it adds a slight nod to the head pivot. No scene code changes when a fuller rig lands.

## State

All interview state is plain JSON under `simState.interviews`, so the existing save and load carry it:

```json
{
  "v": 1,
  "seed": 12345,
  "variants": { "carlos_m": "steady" },
  "asked": { "carlos_m": ["past_shops"] },
  "flags": { "carlos_m": ["flag_name"] },
  "notes": { "carlos_m": [{ "kind": "claim", "key": "tenure", "text": "...", "q": "past_shops" }] },
  "known": { "carlos_m": { "reliabilityPct": "fact", "qualityPct": "claim" } },
  "claimed": { "carlos_m": { "qualityPct": 98 } },
  "rapport": { "carlos_m": 1 },
  "leverage": { "carlos_m": 0 },
  "lotDay": 1,
  "lotMinutes": 0,
  "minutesSpent": 0
}
```

## Files

- `interviews.js`: logic, no DOM. Variants, session state machine, notes, effects.
- `interviews_ui.js`: question list, subtitle, notes panel, clip player, speech motion.
- `interviews_data/*.json`: the authored scripts.
- `tools/interviews/export_voice_scripts.mjs`: script export for recording.
- `tests/interviews.test.mjs`: data validation, reveal logic, effects, save and reload.

## Status: paused on 2026-12-10

Act 2 is locked while the team works on Act 1. This branch holds the design, the system, one full character (`carlos_m`) and the tests. Nothing here is on `main`, and no voice has been recorded.

Done and verified: the lot interview for `carlos_m` end to end (questions, follow-ups, notes, hidden variants, wage effect, lot clock and departures, save and reload), `tests/interviews.test.mjs`, and a scripted browser run with 0 console errors and identical WebGL counts across mount and unmount cycles.

Not started: the other 7 day laborers, hired-crew check-ins, the investors, Arthur Vance, the 18 factory candidates, and voice clips.

### Open coordination points

- **Lot name.** The lot still reads "Home Depot" or "Home Supply Depot" in `act2_hustle.js`, `act2_ui.js`, `depot_lot_3d.js`, `game.html` and `story_beats.js`. epi-hud owns the invented name. No interview line names the store.
- **Clock.** Interview time lives in `simState.interviews.lotMinutes`, advanced only in `advanceClock` in `interviews.js`. epi-logic's clock is on `origin/main` from 21457c4: the state has `clockMin` (minutes since midnight; the day starts at `SIM.DAY_START_MIN`, 6:30 AM). To spend minutes, set `s.clockMin += n; s.timeOfDay = SIM.timeOfDayFromClock(s.clockMin);` and format with `SIM.formatClock`. After merging `origin/main`, make `advanceClock` do that and derive lot minutes from `clockMin - SIM.DAY_START_MIN`, then drop `lotMinutes` and `lotDay`. Departure times are already fixed per character and variant, not rolled per call, so a reload cannot change who left. The crew shift runs 7:00 AM to 3:00 PM; no lot closing time exists.
- **Act lock.** On `origin/main` Act 2 is locked (`SIM.ACTS_UNLOCKED_DEFAULT = 1`) and `enterDepotLot` returns at once. To work behind the lock: in tests call `sim.setActsUnlocked(5)` after requiring `sim.js`; in the browser set localStorage `epiphany_dev_acts` to `5`. This branch predates the lock, so its tests and browser run need those two lines after a merge.
- **HUD tokens.** `interviews_ui.js` uses the old HUD's colors as literals. Swap them for epi-hud's tokens and tooltip helper, and confirm the reserved screen regions.
- **Rig.** epi-mpfb2's skeleton adds bones named `jaw`, `eye_l`, `eye_r`, `lid_upper_l`, `lid_upper_r`, `lid_lower_l`, `lid_lower_r`, `skull`, `neck01` to `neck03`, and keeps `head`. Rest rotations are identity. The jaw opens with positive X rotation; upper lids close with positive X. Unmeasured starting limits: jaw 0 to 0.20 rad, eyes within 0.30 rad, lids 0 to 0.35 rad. `driveSpeech` already finds `jaw` and the lids by name; it does not move the eyes yet.
- **Poses.** epi-appendages plans `poseHandle.setTalking(on, amp)` and clips named `<character>|talk_gesture`. Call it from `driveSpeech`'s caller. The head and root turn must run after the pose update. Seated investors: turn head and neck only.
- **Voice.** epi-narrator records only files whose `status` is `final`. Clips are mono 44.1 kHz MP3 at 96 kbps, -16 LUFS, at `public/audio/interviews/<character_id>/<line_id>.mp3`. Keep every line under 300 characters (the validator enforces it) and never insert a runtime value into a voiced line. The full cast is about 75 minutes of speech and is above the lead's recording budget checkpoint.
- **Investor identity.** `act2_hustle.js` has five funders with their own dialogue and voices; the boardroom has three seats. epi-narrator's working mapping is lead partner = `great_lakes_angels`, technical partner = `motor_city_vc`, financial associate = `sba_bank`. Decide one id per person before writing investor scripts. epi-funding plans about 10 more backers and offered to write the backer-asks-player questions in this format.
- **Garage crew.** epi-crewwork will call `EPIPHANY_INTERVIEWS_UI.open({ characterId, onClose, onChange })` for hired workers and offers `EPIPHANY_CREW_WORK.getWorkerContext(personId)`. Check-in scripts for hired crew do not exist yet, and `open` returns false for a character without a script.

### Real company and product names to replace

The rule is invented names only. These were found and left unchanged:

- `org_hiring.js`, `priorCompany` of the 18 candidates: Dana Drivetrain, BorgWarner, Toyota Motor Mfg, Makino Automotive, Sandvik Coromant Powertrain, Magna Powertrain, Bosch Mobility, ZF Group North America, Alcoa Rolled Products, Lear Corporation, General Motors Global Metals, FANUC America, KUKA Systems, Tesla Gigafactory Automation, Gentex Automotive, Valeo Thermal Systems, Aptiv Powertrain Commercial. Livonia Precision Tool & Die was not checked against a real company.
- `tools/blender/factory_machines.py` and `factory_3d.js`: Haas (VF-3), Kurt (vise), FANUC, Loc-Line.
- `act2_hustle.js`: UPS, Home Depot.
