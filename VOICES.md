# Epiphany voices

Every spoken line in Epiphany is an ElevenLabs recording. This file lists each speaker, the voice chosen, why, and the settings, so any voice can be swapped later.

## Standards

- **Voices:** American, professional-grade ElevenLabs stock or Voice Library voices. No celebrity, "iconic" or impersonation voices. No two characters share a voice. The narrator's voice is used only for narration.
- **Model:** chosen per voice by measurement. `eleven_multilingual_v2` is the default and is used for the narrator and Arthur Vance. `eleven_v3` is used for the player's short thoughts, where it read two-to-six-word lines correctly and v2 clipped them. With the narrator's voice, v3 measured 20 to 30 dB noisier and `eleven_v4` raised his pitch by about 20 Hz, so inline tags are not used for narration.
- **Source format:** `pcm_44100` (lossless). Masters stay outside git.
- **Shipped format:** mono 44.1 kHz MP3 at 128 kbps (96 kbps before 2026-12-11; 8 old clips without a PCM master stay at 96: `v_intro_1`, `v_intro_2`, `v_sub_b`, `v_sub_c`, `v_sub_d`, `v_ship`, `v_morning_ring`, `v_after_call`), -16 LUFS integrated (plus or minus 0.3), true peak under -1 dBTP, silence trimmed at both ends.
- **Checks on every clip:** noise floor, decay at pauses (flag above 180 ms), high-band level, and a speech-to-text pass compared with the script.
- **Phone lines:** every voice heard through the handset (Arthur Vance, the parts counter, Walt, the chain buyer, the receptionist) gets a classic landline treatment in mastering: a steep 300 Hz to 3.4 kHz band, a small lift at 1.8 kHz, and a faint line hiss about 67 dB under full scale (`PHONE_HISS` in the generator). No heavy distortion. No other voice is filtered.

## How a voice is chosen

1. Shortlist three or more candidates whose age, sex, background and manner fit the character.
2. `tools/audio/audition_voices.py` has each candidate read one of the character's own lines, masters it like a shipped clip, measures it and transcribes it.
3. Candidates that fail a quality limit are dropped. Among the rest, the cleanest recording that fits the character wins.

Voices were chosen from measurements and descriptions, not by ear. Audition clips for every candidate are kept outside git so a person can listen and overrule a choice.

## Cast

| Character | Who they are | Voice | Source | Voice ID | Noise floor | Why |
| --- | --- | --- | --- | --- | --- | --- |
| Narrator | Older man telling the story decades later; deep, weathered, old-school Americana | David - Deep, Southern, Cowboy | Voice Library | `0hh7H4ZVAtaGpm1VZyEN` | -80 dB | Chosen by ear from 16 deep voices; gritty and weathered, median pitch 96 to 110 Hz, the cleanest recording of the set |
| The player (inner voice) | Man of about 38, laid-off assembly worker and tinkerer; capable, dry, understated | Roger - Laid-Back, Casual, Resonant | stock | `CwhRBWXzGAHq8TQ4Fs17` | -72 dB | Chosen by ear from 11 voices; laid-back and close, clearly younger and lighter than the narrator |
| Dale Pruitt | Line supervisor at Halvorsen Stamping, 50s; plain, tired, decent, hates delivering the layoff (prologue) | Mike - Multi Trade Expert | Voice Library | `kSSJYNGo5Kev6qgwVloV` | -76 dB | Cleanest of three blue-collar candidates; median pitch 126 Hz, clearly apart from Roger (99 Hz) and David (109 Hz), who share the scene and the game |
| Linda Marsh | HR representative at Halvorsen Stamping, 40s; polite, practiced, flat, reading a script (prologue) | Claire - E-Learning & Corporate Training | Voice Library | `umwdC76NumBsGtudno3p` | -54 dB | Even, unhurried corporate read that fits a scripted layoff; seven candidates all measured between -40 and -55 dB, and Claire was among the cleanest |
| Stan Dombrowski | Packer at Halvorsen Stamping, about 50; big, loud, the joker of the locker room (plant opening) | Joe - Confident Idiot | Voice Library | `qA5SHJ9UjGlW2QwXWR7w` | -73 dB | Loud, blunt, quick; cleaner and livelier than a raspy Southern candidate whose endings fell 10 dB |
| Devon Price | Helper at Halvorsen Stamping, 24; young, quick, eager (plant opening) | Joey Patel - Friendly Customer Support | Voice Library | `h2I5OFX58E5TL5AitYwR` | -72 dB | The only clean young voice that reads well above the rest of the crew (about 150 Hz); read at speed 1.12 so he sounds quick. Two other candidates read at 129 Hz with -50 dB floors |
| Marek Nowak | Machinist at Halvorsen Stamping, 61; dry, slow, flat (plant opening) | Hansi - Kind Swedish grandpa | Voice Library | `RcEmXcISaHUgHOU4uNTz` | -76 dB | Low (about 80 Hz), slow and accented, so he is apart from Walt's gravel and David's American narration. Recast from Tomasz Z, whose takes carried a hiss about 62 dB under the speech; Honza Bílek read no cleaner than Tomasz |
| Hector Ruiz | Setup man at Halvorsen Stamping, 42; quiet and worried (plant opening) | Alejandro - Corporate and Elegant | Voice Library | `sDh3eviBhiuHKi0MjTNq` | -74 dB | Mexican-accented English with a clean, full-band floor. Recast from Jon - Hispanic Male Voice, whose takes carried a broadband hiss 50 to 55 dB under the speech; Sebastian read cleanly but his voice stops near 9 kHz |
| Glen Whitlock | Plant manager at Halvorsen Stamping, 50s; practiced warmth, uneasy underneath (plant opening) | Christian - Friendly American Instructor | Voice Library | `x5jKBpAQmZ4pPWHh3xl6` | -74 dB | A friendly instructor's even warmth for a rehearsed speech, apart from Arthur's firmness and Cliff's and Reid's polish; the cleanest of the plant voices |
| Arthur Vance | Director of Powertrain Procurement, Meridian Auto, 50s | Adam - Dominant, Firm | stock | `pNInz6obpgDQGcFmaJgB` | -73 dB | Cleanest of four candidates; firm and exact, which suits a buyer who is hard on quality |
| Dealer parts counter | Man behind a dealership parts counter, 30s to 40s; bored and flat | Drew - Deadpan Narrator | Voice Library | `lCfIptVKzlPoj4vLmTLz` | -76 dB | Cleanest of four deadpan voices, shortest pause decay |
| Walt | Old job-shop machinist, 70s; gruff, few words | Rusty Malone | Voice Library | `507tTFX0IPtqFzGd1CAL` | -78 dB | Cleanest of four older gravel voices; higher and rougher than the narrator, so the two do not blur |
| Parts chain buyer | Buyer at a national parts chain, 40s, female; brisk and final | Matilda - Knowledgable, Professional | stock | `XrExE9yKIg1WjnnlVkGX` | -74 dB | Professional and crisp; the cleaner candidate was friendlier than the part allows |
| Tier-1 receptionist | Front desk at a large supplier, 20s to 30s, female; pleasant, automatic | Clara - Reassuring Care Coordinator | Voice Library | `cuTixVvCOWFxeH3oGE9m` | -77 dB | Cleanest of three that mastered; calm and polite in a practiced way |
| Uncle Ray | Retired Macomb County HVAC contractor, late 60s | Bill - Wise, Mature, Balanced | stock | `pqHfZKP75CvOlQylNhV4` | -72 dB | Only older voice that passed cleanly; a raspier candidate fit the part but measured 22 dB noisier with a dull top end |
| Great Lakes Hardware Angels partner | Retired Detroit Tier-1 vice president, 60s | Cliff - Warm, Authoritative Narrator | Voice Library | `lFBWqzBMUNR1xG2cyvq0` | -73 dB | Cleanest of four; confident and authoritative without warmth turned up |
| Motor City Frontier Ventures partner | Hardtech seed-fund partner, 40s, female | Sloane - Bold and Polished | Voice Library | `m8AHWg36LJTQWKmfeGVv` | -69 dB | Cleanest of four, shortest pause decay (40 ms); direct and polished |
| Community bank loan officer | Conservative Michigan commercial loan officer, 30s, male | Reid - Corporate Training & E-Learning | Voice Library | `wrHdxd5OU8KhX2yo1gWt` | -71 dB | Calm and even; within 0.3 dB of the cleanest candidate, whose casual manner fit the role less |

The sex and age of the three unnamed funders are casting assumptions, matched to the three boardroom seats (Lead Partner, Technical Hardware Partner, Financial Associate). The four funders other than Arthur Vance are Act 2 characters; their voices are chosen but no lines are recorded.

## Settings

| Speaker | stability | similarity_boost | style | use_speaker_boost |
| --- | --- | --- | --- | --- |
| Narrator | 0.40 | 0.80 | 0.30 (0.45 on `v_eureka`) | true |
| The player | 0.50 | 0.80 | not used by `eleven_v3` | not used |
| Arthur Vance (phone call) | 0.52 | 0.80 | 0.25 | true |
| Linda Marsh | 0.65 | 0.80 | 0.05 (flat, scripted) | true |
| Stan, Devon (speed 1.12) | 0.40 | 0.80 | 0.35 and 0.30 | true |
| Marek | 0.60 | 0.80 | 0.10 (dry, flat) | true |
| Hector | 0.55 | 0.80 | 0.15 | true |
| Glen | 0.45 | 0.80 | 0.25 | true |
| All other characters | 0.50 | 0.80 | 0.20 | true |

## The player's inner voice

The player says only short internal thoughts, two to six words each, never speeches.

- **Direction:** every line is sent to `eleven_v3` with the unspoken prefix `[quietly, thinking out loud to himself] `, seed 11.
- **Treatment:** dry and close. No reverb, no echo, only an 80 Hz high-pass. Mastered to -19 LUFS, 3 dB under the narrator, with one gain for the whole voice so a muttered line stays quieter than a full sentence.
- **Questions:** the quiet direction flattens some questions. Record several takes of every question line and keep one whose pitch rises at the end (4 of 8 test takes of "Six weeks?" rose).
- **Non-word sounds:** the model rejects a line that is only a tag. A short exhale works as `[a short, quiet exhale through the nose] ...`; a breath of a laugh works as `[a short breath of a laugh] Heh.`.
- **Playback:** a thought never overlaps the narrator or a phone voice.
- **Takes:** each line is recorded four to twelve times, half with the quiet direction alone and half with a short delivery note added (for example `[flat, certain]`). A take is kept only if speech-to-text hears the exact words, the clip has no stray sound after the last word, its level is within the voice's normal range, and its pitch moves the right way: up at the end of a question, not up at the end of a statement.
- **The 45 extra thoughts** (`p_look_*`, `p_quiet_*`, `p_beat_*`, `p_fit_*`, `p_dyno_*`, `p_drive_*`, epi-story's lines approved on 2026-12-10): one plain and one directed take each, four for the question, then retakes for the five lines that failed (104 takes). Scripts `tools/audio/takes/roger_more.py` and `roger_more_sel.py`. The selection counts as matches what speech-to-text writes differently but hears the same ("2,400" for "twenty-four hundred", "389" for "three eighty-nine", "should have" for "should've", "vice" for "vise"). The length limit counts each part of a hyphenated word and allows 0.5 s for each written pause. A line whose sentences are each one word ("Good. Next.") is judged by speech-to-text's punctuation instead of pitch, since the step between the two words is not a question. Takes over 2.5 s with more than 180 ms of room decay are rejected, as verify does.

## Narrator status

The narrator is the storyteller looking back: about a dozen short past-tense lines, never instructions, never over a thought or a phone line. The twelve lines below are recorded with David and wired by the Act 1 story as each of its stages lands. As each stage replaces a beat, the older present-tense instruction line for that beat is retired (`v_intro_1` and `v_intro_2`, `v_sub_b`, `v_sub_c`, `v_sub_d`, `v_eureka`, `v_ship`, `v_morning_ring`, `v_after_call`); until then those nine stay in `public/audio/`.

| Line | Text | Takes passed | Ending against the line |
| --- | --- | --- | --- |
| `n_open` | They let you go on a Friday. By Saturday the car was leaking too. | 4 of 6 | -1.4 dB |
| `n_wait` | You had an hour to sit there. Mostly you thought about money. | 6 of 6 | +0.3 dB |
| `n_found` | Most men would've bought the part. You went and found a thermometer. | 6 of 6 | +0.0 dB |
| `n_day1` | You went in that night with a number on a piece of tape. | 5 of 6 | -1.2 dB |
| `n_proto1` | Your father used to say the first one always leaks. | 4 of 12 | -2.3 dB |
| `n_proto2` | The second one taught you more than the first. | 4 of 12 | -2.6 dB |
| `n_day2` | Nine hundred forty dollars was most of what they paid you to leave. | 5 of 6 | -0.2 dB |
| `n_days` | Three days is a long time with nowhere to be. | 5 of 6 | -0.5 dB |
| `n_eureka` | Eighty-two degrees, same as the old one. Only this one would last. | 6 of 6 | -0.8 dB |
| `n_sent` | You sent it off with the numbers in the box. Then you waited. | 6 of 6 | +0.7 dB |
| `n_close` | Twelve units. It wasn't much. It was the first order you ever had. | 6 of 6 | +0.5 dB |
| `n_ring` | The phone rang at six-forty on Tuesday morning. | 4 of 6 | -0.2 dB |

Each line got 6 to 12 takes (punctuation-steered, and the same with an unspoken mood cue as `next_text`). A take also loses the tie-break when its ending pitch rises more than 1 semitone, so a statement does not sound like a question.


- **Direction:** the narrator voice gets no inline tags. Each line is steered with punctuation and short sentences (the `say` field in `tools/audio/audio_manifest.json`); two lines also get an unspoken mood cue as `next_text`. The subtitle (`text`) stays word for word.
- **Landing check:** a take is rejected when its last 0.6 s of speech, or any key phrase, is more than 3 dB under the line's average, when a word is misread, or when the model adds a stray sound after the last word.
- **`v_eureka`:** recorded with style 0.45 and speed 1.07 (about 7% faster). The generator does not apply per-clip settings, so regenerating it needs those two values set by hand.

| Line | Emotion and energy | Key words to land | Pace | Shape |
| --- | --- | --- | --- | --- |
| `v_intro_1` | Grounded, low, unhurried. A man starting a story he has told before. | stubborn hunch; refused to let you sleep | Slow | Stay low and level; each short sentence is its own beat; hold firm through "sleep". |
| `v_intro_2` | Building confidence. A spec read with pride. | Zero electronics; ThermoLock-82 | Slow to medium | Firm on the two short opening sentences; rise slightly into "build the first"; land the product name. |
| `v_sub_b` | Steady, matter-of-fact. A foreman's instruction. | thermal cartridge; no computer needs to touch | Medium | Level; a small dry lift on "no computer"; firm close. |
| `v_sub_c` | Steady, matter-of-fact. Counting off parts. | Core locked; relief disc | Medium | Clipped "Core locked."; the list must not fade; firm on "relief disc". |
| `v_sub_d` | Firm and exact. The stakes of getting it right. | to spec; a leak | Medium | Level on the instruction; a beat before "and a leak"; land "leak" hard, do not trail. |
| `v_eureka` | The peak. Contained excitement: he just watched it work. | Eighty-two degrees; It actually works | Quicker (about 7% faster) | Energy up from the first word; short clipped sentences; pitch rises on "actually works"; never a shout. The fuel-loss sentence was cut from the recorded take because the bench cannot measure it. |
| `v_ship` | Pride and resolve. | Meridian Auto; Tomorrow changes everything | Medium | Steady through the list; settle on "get some sleep"; firm and certain on the last sentence. |
| `v_morning_ring` | Tension and anticipation. | spill their coffee; Answer it | Medium, with a held pause | Quiet start; pause after "at dawn"; wry on "coffee"; "Answer it" is a firm command. |
| `v_after_call` | Satisfaction, with the weight of what comes next. | purchase order; a factory floor | Slow to medium | Even on the numbers; firm on "You have a purchase order."; build through the list; a beat before "to a factory floor" and land it. |

## David's hints

David also voices the 44 stall hints (`h_*`, written by epi-story in ACT1_STORY.md section 13): the objective said aloud when the player stalls. They are read calm, close and quieter than his story lines: voice `narrator_hint` in the manifest (same voice, stability 0.50, style 0.15, no mood cue), mastered to -19 LUFS, 3 dB under the story lines. Each hint plays once per save, through the narrator queue, and never over a story line, a thought or a phone line.

- **Takes:** one take per hint, a second only when a gate failed (52 takes for 44 hints).
- **Gates:** exact words (speech-to-text cannot tell "dye" from "die" or hear the elided d in "machined parts", so those two count as matches), noise under -60 dB, no stray sound after the last word, the last 0.6 s no more than 4 dB under the line's average (3 dB for story lines; a calm read falls a little more), and 3.2 s at most. All 44 run 0.9 to 2.6 s.
- **Popup hints:** 18 more (`hint_*`, epi-hud's inventory of hints that pop up by themselves, worded with epi-story): the controls hint, first-use prompts, task changes and notices, in the same read and loudness. Four task changes reuse stall hints (`h_test`, `h_pack`, `h_sleep`, `h_phone`). Two takes are kept past a gate: `hint_keys` runs 3.3 s because it spells out four keys, and `hint_not_yet_phone` has a noise floor of -55 dB (quiet once mastered 3 dB down).
- **Bench hints:** 4 more for hand assembly, wired by epi-assembly: `hint_next_glowing` ("Next part's the one glowing on the mat."), `hint_clamp_vise` ("Clamp the housing. Turn the vise handle."), `hint_torque_wrench` ("Bolt's snug. Put the torque wrench on it.") and `hint_torque_click` ("Pull the wrench round till it clicks."). Speech-to-text hears "vise" as "vice", and cannot hear the 's in "Bolt's snug" because it runs into the s of "snug", so both count as matches. `hint_torque_click`'s chosen take had 0.7 s of silence after the last word, cut from the master.

## Prologue (Halvorsen Stamping)

epi-story's 21 prologue lines, word for word: David's `n_pro_open` and `n_open_pro` (the garage opening when the prologue ran), 13 player thoughts (`p_pro_*`), Dale's three lines and Linda's four (`v_pro_*`). Dale and Linda are in the room, so no phone treatment. Three takes per line (plain twice, once with an unspoken mood cue for the voices, or the delivery tag for the thoughts), gated like the rest. Two things to know: Linda's long line ends 5.5 dB under its average and her takes sit at a -54 dB noise floor. Both are in character for a flat scripted read and inaudible under the plant bed.

Two plant beds (ElevenLabs sound generation, 20 s loops at -26 LUFS, checked by speech-to-text for stray voices): `a_plant_floor` (presses, conveyor, air, a distant forklift) and `a_plant_stopped` (the hall after the lines stop). The first take of the stopped bed had a laugh in it and was regenerated.

## The longer plant opening (locker room and all-hands)

epi-story's 23 lines from ACT1_STORY.md section 14.1, word for word: the locker room chatter (`v_lk_*`, Stan, Devon, Marek and Hector), Dale over the plant PA (`v_pa_allhands`), Glen's all-hands speech (`v_ah_mgr_*`), the crew's three reactions (`v_ah_marek`, `v_ah_hector`, `v_ah_stan`) and three of Roger's thoughts (`p_lk_suits`, `p_lk_doughnuts`, `p_ah_who`). Scripts `tools/audio/takes/plant_cast.py` (a free search: library metadata and each voice's public preview, measured for pitch and noise), `plant_takes.py` and `plant_sel.py`.

- **Casting:** two or three finalists a role read one real line of that role, and the winner's audition counts as one of its takes. The crew is spread apart by pitch and accent: Marek about 80 Hz and accented, Glen about 95 Hz, Hector about 120 Hz and accented, Stan about 125 Hz, Devon about 150 Hz, against Roger's 99 Hz and David's 109 Hz.
- **Takes:** a plain and a cued take a line (the cue is unspoken text after the line that sets its delivery, as for the prologue). Kept only with the exact words, a noise floor of -53 dB or better, room decay of 180 ms or less and an ending no more than 6 dB under the line. Speech-to-text writes "doughnuts" as "donuts", "nine" as "9:00" and "Halvorsen" as "Halverson", so those count as matches.
- **The PA:** `v_pa_allhands` is Dale's voice (`dale_pa`) through `pa_eq`: a 450 Hz to 4.2 kHz horn band with a 2 kHz honk, light saturation and two reflections off the hall walls (110 and 240 ms). Speech-to-text still hears every word.
- **In the room:** a character's line can be placed where its speaker stands with `playVoice(id, speaker, text, { at })`, where `at` is a position or a function returning one. It plays through an HRTF panner with inverse distance falloff, and the listener follows the camera, so the locker room is overheard from wherever Roger stands.

## Not cast yet

- **Day laborers** (Carlos M., Devon R., Hector V., Toby K., Marek P., Elena S., Big Ray, Jules D.): on hold with the rest of Act 2.
- **Factory hire candidates** (18) and **OEM contacts**: no dialogue exists yet.

## Swapping a voice

1. Add the new voice to the character's `candidates` in `tools/audio/casting.json` and run `python3 tools/audio/audition_voices.py --only <character_id>`.
2. For the narrator or the phone call, set `voice_id` under `voices` in `tools/audio/audio_manifest.json` and run `python3 tools/audio/generate_epiphany_audio.py generate --force --only <clip ids>`.
3. Update the table above.
