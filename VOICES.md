# Epiphany voices

Every spoken line in Epiphany is an ElevenLabs recording. This file lists each speaker, the voice chosen, why, and the settings, so any voice can be swapped later.

## Standards

- **Voices:** American, professional-grade ElevenLabs stock or Voice Library voices. No celebrity, "iconic" or impersonation voices. No two characters share a voice. The narrator's voice is used only for narration.
- **Model:** `eleven_multilingual_v2`. `eleven_v3` was compared on two dialogue lines on 2026-12-10. On a clean stock voice the two measured the same. On a raspy Voice Library voice, v3 raised the noise floor by about 10 dB and lengthened the decay at pauses from 100 ms to 190 ms, so v2 stays the default.
- **Source format:** `pcm_44100` (lossless). Masters stay outside git.
- **Shipped format:** mono 44.1 kHz MP3 at 96 kbps, -16 LUFS integrated (plus or minus 0.3), true peak under -1 dBTP, silence trimmed at both ends.
- **Checks on every clip:** noise floor, decay at pauses (flag above 180 ms), high-band level, and a speech-to-text pass compared with the script.
- **Phone lines:** Arthur Vance's phone-call clips get a telephone band-pass (240 Hz to 4.4 kHz) in mastering. No other voice is filtered.

## How a voice is chosen

1. Shortlist three or more candidates whose age, sex, background and manner fit the character.
2. `tools/audio/audition_voices.py` has each candidate read one of the character's own lines, masters it like a shipped clip, measures it and transcribes it.
3. Candidates that fail a quality limit are dropped. Among the rest, the cleanest recording that fits the character wins.

Voices were chosen from measurements and descriptions, not by ear. Audition clips for every candidate are kept outside git so a person can listen and overrule a choice.

## Cast

| Character | Who they are | Voice | Source | Voice ID | Noise floor | Why |
| --- | --- | --- | --- | --- | --- | --- |
| Narrator | Documentary-style narrator of the story | Jason - Warm American Storyteller | Voice Library | `FmtiHEcHpocK7YiZwa46` | -56 to -58 dB | Warm baritone near 110 Hz, clean and dry, mature and grounded without sounding like a trailer |
| Arthur Vance | Director of Powertrain Procurement, Meridian Auto, 50s | Adam - Dominant, Firm | stock | `pNInz6obpgDQGcFmaJgB` | -73 dB | Cleanest of four candidates; firm and exact, which suits a buyer who is hard on quality |
| Uncle Ray | Retired Macomb County HVAC contractor, late 60s | Bill - Wise, Mature, Balanced | stock | `pqHfZKP75CvOlQylNhV4` | -72 dB | Only older voice that passed cleanly; a raspier candidate fit the part but measured 22 dB noisier with a dull top end |
| Great Lakes Hardware Angels partner | Retired Detroit Tier-1 vice president, 60s | Cliff - Warm, Authoritative Narrator | Voice Library | `lFBWqzBMUNR1xG2cyvq0` | -73 dB | Cleanest of four; confident and authoritative without warmth turned up |
| Motor City Frontier Ventures partner | Hardtech seed-fund partner, 40s, female | Sloane - Bold and Polished | Voice Library | `m8AHWg36LJTQWKmfeGVv` | -69 dB | Cleanest of four, shortest pause decay (40 ms); direct and polished |
| Community bank loan officer | Conservative Michigan commercial loan officer, 30s, male | Reid - Corporate Training & E-Learning | Voice Library | `wrHdxd5OU8KhX2yo1gWt` | -71 dB | Calm and even; within 0.3 dB of the cleanest candidate, whose casual manner fit the role less |

The sex and age of the three unnamed funders are casting assumptions, matched to the three boardroom seats (Lead Partner, Technical Hardware Partner, Financial Associate).

## Settings

| Speaker | stability | similarity_boost | style | use_speaker_boost |
| --- | --- | --- | --- | --- |
| Narrator | 0.48 | 0.80 | 0.30 | true |
| Arthur Vance (phone call) | 0.52 | 0.80 | 0.25 | true |
| All other characters | 0.50 | 0.80 | 0.20 | true |

## Not cast yet

- **Day laborers** (Carlos M., Devon R., Hector V., Toby K., Marek P., Elena S., Big Ray, Jules D.): waiting for each person's final identity and interview script.
- **Factory hire candidates** (18) and **OEM contacts**: no dialogue exists yet.
- **The player (the Inventor):** not voiced.

## Swapping a voice

1. Add the new voice to the character's `candidates` in `tools/audio/casting.json` and run `python3 tools/audio/audition_voices.py --only <character_id>`.
2. For the narrator or the phone call, set `voice_id` under `voices` in `tools/audio/audio_manifest.json` and run `python3 tools/audio/generate_epiphany_audio.py generate --force --only <clip ids>`.
3. Update the table above.
