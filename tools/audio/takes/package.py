import json, os, shutil, sys
sys.argv = sys.argv[:1]
import takes as T
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_narrator_us/david_directed"
res = [r for r in json.load(open(OUT + "/takes/metrics.json")) if "error" not in r]
def get(c, v, s): return [r for r in res if r["clip"] == c and r["var"] == v and r["seed"] == s][0]
PICK = {"v_intro_1": (("punct", 3), ("context", 3)), "v_intro_2": (("punct", 1), ("context", 2)), "v_sub_b": (("context", 1), ("punct", 2)), "v_sub_c": (("context", 1), ("context", 2)),
        "v_sub_d": (("punct", 2), ("context", 2)), "v_eureka": (("quick", 2), ("punct", 3)), "v_ship": (("punct", 2), ("context", 2)), "v_morning_ring": (("answerbang", 1), ("context", 1)), "v_after_call": (("punct", 1), ("context", 2))}
LABEL = {"punct": "punctuation", "context": "punctuation+mood-cue", "answerbang": "firm-ending", "quick": "punctuation+7pct-faster"}
PLANTXT = {
 "v_intro_1": ("Grounded, low, unhurried. A man starting a story he has told before.", "stubborn hunch; refused to let you sleep", "Slow", "Stay low and level; each short sentence is its own beat; hold firm through \"sleep\"."),
 "v_intro_2": ("Building confidence. A spec read with pride.", "Zero electronics; ThermoLock-82", "Slow to medium", "Firm on the two short opening sentences; rise slightly into \"build the first\"; land the product name."),
 "v_sub_b": ("Steady, matter-of-fact. A foreman's instruction.", "thermal cartridge; no computer needs to touch", "Medium", "Level; a small dry lift on \"no computer\"; firm close."),
 "v_sub_c": ("Steady, matter-of-fact. Counting off parts.", "Core locked; relief disc", "Medium", "Clipped \"Core locked.\"; the list must not fade; firm on \"relief disc\"."),
 "v_sub_d": ("Firm and exact. The stakes of getting it right.", "to spec; a leak", "Medium", "Level on the instruction; a beat before \"and a leak\"; land \"leak\" hard, do not trail."),
 "v_eureka": ("The peak. Contained excitement: he just watched it work.", "thirteen percent; It actually works", "Quicker (about 7% faster)", "Energy up from the first word; short clipped sentences; a held beat before \"thirteen percent\"; pitch rises on \"actually works\"; never a shout."),
 "v_ship": ("Pride and resolve.", "Meridian Auto; Tomorrow changes everything", "Medium", "Steady through the list; settle on \"get some sleep\"; firm and certain on the last sentence."),
 "v_morning_ring": ("Tension and anticipation.", "spill their coffee; Answer it", "Medium, with a held pause", "Quiet start; pause after \"at dawn\"; wry on \"coffee\"; \"Answer it\" is a firm command."),
 "v_after_call": ("Satisfaction, with the weight of what comes next.", "purchase order; a factory floor", "Slow to medium", "Even on the numbers; firm on \"You have a purchase order.\"; build through the list; a beat before \"to a factory floor\" and land it."),
}
F = OUT + "/for_tim"; shutil.rmtree(F, ignore_errors=True); os.makedirs(F)
md = ["# Narrator: David, directed takes for Tim", "",
 "Voice: David - Deep, Southern, Cowboy (`0hh7H4ZVAtaGpm1VZyEN`), model `eleven_multilingual_v2`, stability 0.40, similarity 0.80, style 0.30 (0.45 on v_eureka). Mastered like the shipped clips: mono MP3 96 kbps, -16 LUFS.", "",
 "Nothing here is shipped. Each line has a chosen take and one alternate. The subtitle text is unchanged on every line.", "",
 "## Delivery plan", "", "| Line | Emotion and energy | Key words to land | Pace | Shape |", "| --- | --- | --- | --- | --- |"]
for c in PICK: e, k, p, s = PLANTXT[c]; md.append(f"| `{c}` | {e} | {k} | {p} | {s} |")
md += ["", "## How landing was measured", "",
 "- **Ending:** loudness of the last 0.6 s of speech against the line's average, in dB, and its pitch against the line's median, in semitones (st). A take is rejected when the ending is more than 3 dB under the average.",
 "- **Key words:** the same two numbers for each key phrase, located with word timestamps from speech-to-text. A take is rejected when a key phrase is more than 3 dB under the average.",
 "- **Also rejected:** misreads, and takes with a stray sound after the last word.",
 "- 0 dB means as loud as the line's average. A natural sentence ending sits 1 to 3 dB under it.", "",
 "## Takes", "", "| File | Ending | Key words | Length | Loudness | Peak |", "| --- | --- | --- | --- | --- | --- |"]
directions = ["", "## Direction used per line", ""]
manifest = {}
for i, (c, picks) in enumerate(PICK.items(), 1):
    for label, (v, s) in zip(("chosen", "alternate"), picks):
        r = get(c, v, s); fn = f"{i}_{c}__{label}__{LABEL[v]}_take{s}.mp3"; shutil.copy(r["file"], f"{F}/{fn}")
        kk = "; ".join(f"\"{k[4:]}\" {val[0]:+.1f} dB, {val[1]:+.1f} st" for k, val in r.items() if k.startswith("key:"))
        md.append(f"| `{fn}` | {r['end_db']:+.1f} dB, {r['end_st']:+.1f} st | {kk} | {r['dur']:.1f} s | {r['lufs']:.1f} LUFS | {r['tp']:.1f} dBTP |")
        if label == "chosen":
            say = r.get("say") or T.PLAN[c]["say"]; cue = T.PLAN[c]["nxt"].strip() if v in ("context",) else None
            manifest[c] = {"say": say, "seed": s, "var": v, "raw": r["file"].replace("/takes/", "/takes/raw/").replace(".mp3", ".wav")}
            total = len([x for x in res if x["clip"] == c])
            directions.append(f"- **`{c}`** ({total} takes recorded). Text sent to the voice: \"{say}\"" + (f" Unspoken mood cue after the line: \"{cue}\"" if cue else ""))
md += directions + ["", "The mood cue is passed to the model as the text that follows the line (`next_text`); it is never spoken. Takes where the model started to speak it were rejected.", ""]
open(F + "/TAKES.md", "w").write("\n".join(md)); json.dump(manifest, open(OUT + "/chosen.json", "w"), indent=1)
print("\n".join(md[-45:]))
