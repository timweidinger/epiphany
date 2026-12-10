import json, os, sys
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_narrator_us/david_hints"
LINES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lines.json")))
res = [r for r in json.load(open(OUT + "/takes/metrics.json")) if "error" not in r]
# Speech-to-text cannot tell "dye" from "die", or hear the elided d in "machined parts"
SAME = {"die": "dye", "machine": "machined"}
def wer_ok(r):
    import re
    norm = lambda t: [SAME.get(w, w) for w in re.findall(r"[a-z0-9']+", t.lower().replace("10", "ten"))]
    return norm(r["heard"]) == norm(LINES[r["clip"]])
def gate(r):
    why = []
    if not wer_ok(r): why.append("misread: " + r["heard"])
    if r["noise"] > -60: why.append("noise")
    if r["end_db"] < -8: why.append("trailing sound")
    elif r["end_db"] < -4.0: why.append("ending drops")
    if r["dur"] > 3.2: why.append("long")
    return why
chosen = {}; fails = []
for cid in LINES:
    ok = sorted([r for r in res if r["clip"] == cid and not gate(r)], key=lambda r: r["end_db"] - 0.5 * max(0, (r["end_st"] or 0) - 1.0), reverse=True)
    if not ok: fails.append((cid, [gate(r) for r in res if r["clip"] == cid])); continue
    b = ok[0]; chosen[cid] = dict(text=LINES[cid], seed=b["seed"], raw=b["raw"], dur=b["dur"], end_db=b["end_db"], takes=len([r for r in res if r["clip"] == cid]))
json.dump(chosen, open(OUT + "/chosen.json", "w"), indent=1)
print(len(chosen), "chosen; fails", fails)
print("takes", len(res), "durations", min(v["dur"] for v in chosen.values()), max(v["dur"] for v in chosen.values()))
