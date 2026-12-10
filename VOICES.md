# Epiphany voices

Every spoken line in Epiphany is an ElevenLabs recording. This file lists each speaker, the voice chosen, why, and the settings, so any voice can be swapped later.

## Standards

- **Voices:** American, professional-grade ElevenLabs stock or Voice Library voices. No celebrity, "iconic" or impersonation voices. No two characters share a voice. The narrator's voice is used only for narration.
- **Model:** chosen per voice by measurement. `eleven_multilingual_v2` is the default and is used for the narrator and Arthur Vance. `eleven_v3` is used for the player's short thoughts, where it read two-to-six-word lines correctly and v2 clipped them. With the narrator's voice, v3 measured 20 to 30 dB noisier and `eleven_v4` raised his pitch by about 20 Hz, so inline tags are not used for narration.
- **Source format:** `pcm_44100` (lossless). Masters stay outside git.
- **Shipped format:** mono 44.1 kHz MP3, -16 LUFS integrated (plus or minus 0.3), true peak under -1 dBTP, silence trimmed at both ends. Bitrate: 96 kbps for the narrator and Arthur Vance's three call lines; 64 kbps for the player's thoughts and 48 kbps for the other phone lines, to keep `dist/` under its size limit. At 64 kbps the thoughts keep their full high band (no change above 11 kHz); the phone lines carry nothing above 4.4 kHz, so 48 kbps loses nothing they contain. Set per voice or per clip with `kbps` in the manifest.
- **Checks on every clip:** noise floor, decay at pauses (flag above 180 ms), high-band level, and a speech-to-text pass compared with the script.
- **Phone lines:** every voice heard through the handset (Arthur Vance, the parts counter, Walt, the chain buyer, the receptionist) gets a telephone band-pass (240 Hz to 4.4 kHz) in mastering. No other voice is filtered.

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
| All other characters | 0.50 | 0.80 | 0.20 | true |

## The player's inner voice

The player says only short internal thoughts, two to six words each, never speeches.

- **Direction:** every line is sent to `eleven_v3` with the unspoken prefix `[quietly, thinking out loud to himself] `, seed 11.
- **Treatment:** dry and close. No reverb, no echo, only an 80 Hz high-pass. Mastered to -19 LUFS, 3 dB under the narrator, with one gain for the whole voice so a muttered line stays quieter than a full sentence.
- **Questions:** the quiet direction flattens some questions. Record several takes of every question line and keep one whose pitch rises at the end (4 of 8 test takes of "Six weeks?" rose).
- **Non-word sounds:** the model rejects a line that is only a tag. A short exhale works as `[a short, quiet exhale through the nose] ...`; a breath of a laugh works as `[a short breath of a laugh] Heh.`.
- **Playback:** a thought never overlaps the narrator or a phone voice.
- **Takes:** each line is recorded four to twelve times, half with the quiet direction alone and half with a short delivery note added (for example `[flat, certain]`). A take is kept only if speech-to-text hears the exact words, the clip has no stray sound after the last word, its level is within the voice's normal range, and its pitch moves the right way: up at the end of a question, not up at the end of a statement.

## Narrator status

David voices all nine narrator lines in `public/audio/` (`v_intro_1`, `v_intro_2`, `v_sub_b`, `v_sub_c`, `v_sub_d`, `v_eureka`, `v_ship`, `v_morning_ring`, `v_after_call`). **These are an interim:** the lines are due to change with the Act 1 story, so expect them to be re-recorded or retired. Each was chosen from 6 to 15 directed takes.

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
| `v_eureka` | The peak. Contained excitement: he just watched it work. | thirteen percent; It actually works | Quicker (about 7% faster) | Energy up from the first word; short clipped sentences; a held beat before "thirteen percent"; pitch rises on "actually works"; never a shout. |
| `v_ship` | Pride and resolve. | Meridian Auto; Tomorrow changes everything | Medium | Steady through the list; settle on "get some sleep"; firm and certain on the last sentence. |
| `v_morning_ring` | Tension and anticipation. | spill their coffee; Answer it | Medium, with a held pause | Quiet start; pause after "at dawn"; wry on "coffee"; "Answer it" is a firm command. |
| `v_after_call` | Satisfaction, with the weight of what comes next. | purchase order; a factory floor | Slow to medium | Even on the numbers; firm on "You have a purchase order."; build through the list; a beat before "to a factory floor" and land it. |

## Not cast yet

- **Day laborers** (Carlos M., Devon R., Hector V., Toby K., Marek P., Elena S., Big Ray, Jules D.): on hold with the rest of Act 2.
- **Factory hire candidates** (18) and **OEM contacts**: no dialogue exists yet.

## Swapping a voice

1. Add the new voice to the character's `candidates` in `tools/audio/casting.json` and run `python3 tools/audio/audition_voices.py --only <character_id>`.
2. For the narrator or the phone call, set `voice_id` under `voices` in `tools/audio/audio_manifest.json` and run `python3 tools/audio/generate_epiphany_audio.py generate --force --only <clip ids>`.
3. Update the table above.
