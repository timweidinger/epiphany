import json, os, shutil, statistics
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_narrator_us/david_directed"
res = [r for r in json.load(open(OUT + "/takes/metrics.json")) if "error" not in r]
order = ["v_intro_1", "v_intro_2", "v_sub_b", "v_sub_c", "v_sub_d", "v_eureka", "v_ship", "v_morning_ring", "v_after_call"]
def keys(r): return {k[4:]: v for k, v in r.items() if k.startswith("key:")}
def gate(r):
    why = []
    if r["wer"] > 0.10: why.append("misread")
    if r["noise"] > -60: why.append("noise")
    if r["end_db"] < -8: why.append("trailing sound after the last word")
    elif r["end_db"] < -3.0: why.append("ending drops")
    for k, v in keys(r).items():
        if v is None: why.append(f"'{k}' not found")
        elif v[0] < -3.0: why.append(f"'{k}' drops")
    if r["var"] in ("pickitup", "pickup"): why.append("reworded; not needed")
    return why
def score(r):
    ks = [v[0] for v in keys(r).values() if v]
    s = r["end_db"] + (sum(ks) / len(ks) if ks else -9)
    if r["clip"] == "v_eureka":
        st = keys(r)["actually works"][1] or 0
        s += 0.3 * st - 1.0 * (r["dur"] - 12)
    return s
T = OUT + "/for_tim"; shutil.rmtree(T, ignore_errors=True); os.makedirs(T)
rows = []; chosen = {}
for i, cid in enumerate(order, 1):
    takes = [r for r in res if r["clip"] == cid]
    ok = sorted([r for r in takes if not gate(r)], key=score, reverse=True)
    best = ok[0]; alt = next((r for r in ok[1:] if r["var"] != best["var"]), ok[1] if len(ok) > 1 else None)
    chosen[cid] = best
    for label, r in (("chosen", best), ("alternate", alt)):
        if not r: continue
        fn = f"{i}_{cid}__{label}__{r['var']}_take{r['seed']}.mp3"; shutil.copy(r["file"], f"{T}/{fn}")
        kk = "; ".join(f"{k} {v[0]:+.1f} dB, {v[1]:+.1f} st" for k, v in keys(r).items())
        rows.append((cid, label, fn, r["dur"], r["end_db"], r["end_st"], kk, r["lufs"], r["tp"], r["noise"]))
    print(cid, "takes", len(takes), "passed", len(ok), "| chosen", best["var"], best["seed"], round(score(best), 1), "| alt", alt and (alt["var"], alt["seed"]), "| rejected:", {f"{r['var']}{r['seed']}": gate(r) for r in takes if gate(r)})
json.dump({c: {"var": r["var"], "seed": r["seed"], "file": r["file"]} for c, r in chosen.items()}, open(OUT + "/chosen.json", "w"), indent=1)
json.dump(rows, open(OUT + "/rows.json", "w"))
