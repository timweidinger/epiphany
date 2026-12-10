import json, sys, re
sys.argv = sys.argv[:1]
import ntakes as N
OUT = N.OUT; res = [r for r in json.load(open(OUT + "/takes/metrics.json")) if "error" not in r]
def keys(r): return {k[4:]: v for k, v in r.items() if k.startswith("key:")}
def wer(r): return N.g.word_error_rate(N.PLAN[r["clip"]]["text"].replace("would've", "would have"), r["heard"])
def gate(r):
    why = []
    if wer(r) > 0.10: why.append("misread: " + r["heard"])
    if r["noise"] > -60: why.append(f"noise {r['noise']}")
    if r["end_db"] < -8: why.append("trailing sound after the last word")
    elif r["end_db"] < -3.0: why.append("ending drops")
    for k, v in keys(r).items():
        if v is None: why.append(f"'{k}' not found")
        elif v[0] < -3.0: why.append(f"'{k}' drops")
    return why
def score(r):
    ks = [v[0] for v in keys(r).values() if v]
    return r["end_db"] + sum(ks) / len(ks) - 0.7 * max(0, (r["end_st"] or 0) - 1.0)
chosen = {}
for cid in N.PLAN:
    takes = [r for r in res if r["clip"] == cid]
    ok = sorted([r for r in takes if not gate(r)], key=score, reverse=True)
    best = ok[0]; alt = next((r for r in ok[1:] if r["var"] != best["var"]), ok[1] if len(ok) > 1 else None)
    p = N.PLAN[cid]
    chosen[cid] = dict(text=p["text"], say=p["say"], next_text=p["nxt"] if best["var"] == "context" else None, seed=best["seed"], var=best["var"], raw=best["raw"], file=best["file"], dur=best["dur"], end_db=best["end_db"], keys=keys(best), alt=alt and alt["file"], passed=len(ok), takes=len(takes))
    print(f"{cid:9s} {len(ok)}/{len(takes)} chosen {best['var']} s{best['seed']} dur={best['dur']} end={best['end_db']} keys={keys(best)} | rejected {[(r['var'][0]+str(r['seed']), gate(r)[0][:30]) for r in takes if gate(r)]}")
json.dump(chosen, open(OUT + "/chosen.json", "w"), indent=1)
