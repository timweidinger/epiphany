# Picks one take per line for plant_takes.py and writes chosen.json. No credits.
# Character gates (as for the prologue's Dale and Linda): exact words after normalizing what speech-to-text writes
# differently ("donuts", "9:00", "Halverson"), noise floor -53 dB or better (the room bed masks it), room decay
# 180 ms or less, the last 0.6 s no more than 6 dB under the line (one documented exception below), no trailing
# silence. Roger's thoughts use roger_more_sel.py's rules. Usage: python3 tools/audio/takes/plant_sel.py
import json, re, sys
sys.argv = sys.argv[:1]
import plant_takes as T
OUT = T.OUT
# "o'clock" is dropped on both sides: speech-to-text writes "nine in the morning" and "nine o'clock" both as "9:00".
SAME = [(r"\bdonuts\b", "doughnuts"), (r"\b9:00\b|\b9\b", "nine"), (r"\bhalverson\b", "halvorsen")]
def norm(t):
    t = t.lower()
    for a, b in SAME: t = re.sub(a, b, t)
    return [w for w in T.g.norm_words(t) if w != "oclock"]
ENDING_EXCEPTIONS = {"v_lk_hector_friday": -7.0}  # this voice lands "afternoon" 6.3 to 6.7 dB down in all four takes
def gate(r):
    why = []
    if norm(r["heard"]) != norm(r["text"]): why.append("misread: " + r["heard"])
    if r["noise"] > -53: why.append(f"noise {r['noise']}")
    if r["decay"] is not None and r["decay"] > 180: why.append(f"decay {r['decay']}")
    if r["end_db"] < -20: why.append("trailing silence")
    elif r["end_db"] < ENDING_EXCEPTIONS.get(r["clip"], -6.0): why.append(f"ending {r['end_db']}")
    return why
def score(r): return min(r["end_db"], 0) * 1.0 + min(0, -r["noise"] - 60) * 0.2
res = [r for r in json.load(open(OUT + "/metrics.json")) if "error" not in r]
chosen, fails = {}, []
for cid, (role, text, cue) in T.LINES.items():
    vid = T.voice_for(role)
    ts = [r for r in res if r["clip"] == cid and r["voice"] == vid]
    ok = sorted([r for r in ts if not gate(r)], key=score, reverse=True)
    if not ok: fails.append(cid); print("NO PASS", cid, [(r["var"], r["seed"], gate(r)) for r in ts]); continue
    b = ok[0]; chosen[cid] = dict(kind="voice", role=role, voice=vid, var=b["var"], seed=b["seed"], next_text=b["next_text"], raw=b["raw"], dur=b["dur"], end_db=b["end_db"], noise=b["noise"], f0=b["f0"], takes=len(ts), passed=len(ok))
    print(f"{cid:22s} {len(ok)}/{len(ts)} {b['var']:7s} s{b['seed']} dur={b['dur']:.2f} end={b['end_db']:+.1f} noise={b['noise']} f0={b['f0']}")
ALLDB = -17.65
rres = [r for r in json.load(open(T.P.OUT + "/metrics.json")) if "error" not in r]
for pid, (text, tag, intent) in T.ROGER.items():
    def rgate(r):
        why = []
        if norm(r["heard"]) != norm(text): why.append("misread")
        spoken = len(text.replace("-", " ").split()); pauses = len(re.findall(r"[.,?](?=.)", text.strip()))
        if r["dur"] > 0.75 + 0.45 * spoken + 0.5 * pauses: why.append("long")
        if not (ALLDB - 7 <= r["db"] <= ALLDB + 5): why.append("level")
        if r["rise"] is not None and r["rise"] > 2.5: why.append("rises")
        return why
    ts = [r for r in rres if r["id"] == pid]
    ok = sorted([r for r in ts if not rgate(r)], key=lambda r: -abs(r["db"] - ALLDB) * 0.3 - max(0, r["rise"] or 0) + (0.5 if r["var"] == "base" else 0), reverse=True)
    if not ok: fails.append(pid); print("NO PASS", pid, [(r["var"], rgate(r)) for r in ts]); continue
    b = ok[0]; chosen[pid] = dict(kind="thought", var=b["var"], seed=b["seed"], say=b["say"], raw=f"{T.P.OUT}/raw/{pid}__{b['var']}__s{b['seed']}.wav", dur=b["dur"])
    print(f"{pid:22s} {len(ok)}/{len(ts)} {b['var']:8s} dur={b['dur']:.2f} db={b['db']} rise={b['rise']}")
json.dump(chosen, open(OUT + "/chosen.json", "w"), indent=1)
print(len(chosen), "chosen; fails:", fails)
