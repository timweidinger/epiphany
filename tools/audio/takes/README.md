# Voice take scripts

These scripts cast voices, record several takes of each line through ElevenLabs, measure every take, and pick the one that passes the gates described in `VOICES.md`. The chosen take's lossless master then goes through `../generate_epiphany_audio.py remaster`, which writes the shipped MP3.

Run them from the repo root, for example `python3 tools/audio/takes/prologue.py`. Takes, metrics and listening files go to the proof folders under `/home/tim/dirac/docs/epiphany/proofs/` named in each script's `OUT`, not into the repo.

## The API key

The scripts never hold a key. `el.py` calls `get_api_key()` in `../generate_epiphany_audio.py`. That function reads `ELEVENLABS_API_KEY` from the environment. If the variable is unset, it reads the same variable from an interactive zsh. Never print the key or write it to a file.

## Shared code

- `el.py`: imports the generator and gets the key.
- `f0.py`: pitch (f0) of a clip, used for the rising-ending gate.
- `direct.py`: text to speech, speech to text, and the take measurements (word error rate, noise floor, ending level, key-phrase level and pitch).

## By job

| Job | Scripts |
| --- | --- |
| Search the voice library and shortlist voices | `lib.py`, `search.py`, `deep.py`, `shortlist.py`, `player_search.py` |
| Audition voices and models | `audition.py`, `narr2.py`, `narr2b.py`, `narr2c.py`, `player.py`, `v3.py`, `roger.py`, `roger2.py` |
| Narrator takes (David) | `takes.py`, `takes2.py`, `takes3.py`, `bake.py`, `select_takes.py`, `package.py`, `ntakes.py`, `nsel.py` |
| Hint takes (`lines.json`, `popup_lines.json`) | `htakes.py`, `hsel.py`, `hsel_popup.py` |
| Player thoughts (Roger) | `ptakes.py`, `psel.py`, `pmore.py`, `reword_run.py`, `reword_sel.py` |
| Phone voices (Arthur, landline) | `phone.py`, `arthur_more.py`, `arthur_check.py` |
| Prologue (Dale, Linda, Roger, David) | `prologue.py` |
| Ambience check (speech to text on the beds) | `ambstt.py` |
| Credits used on the account | `survey.py` |

Most scripts record or select one batch for a decision already made. Read a script before rerunning it, since a rerun spends credits.
