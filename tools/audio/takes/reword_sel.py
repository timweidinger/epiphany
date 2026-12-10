import sys, json, math, statistics
sys.argv = sys.argv[:1]
import ptakes as P
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_player_voice/takes_reword"
res = json.load(open(OUT + "/metrics.json")); alldb = -17.65
TXT = {"p_cant_read": "Stamp's worn off.", "p_binding": "It drags."}
def ending(mp3):
    x = P.pcm16k(mp3); hop = 320
    fr = [sum(v*v for v in x[i:i+hop])/hop for i in range(0, len(x)-hop, hop)]
    thr = max(fr) * 10**(-35/10); idx = [i for i, p in enumerate(fr) if p > thr]
    sp = fr[idx[0]:idx[-1]+1]; tail = sp[-int(0.35*16000/hop):]
    top = sorted(sp)[len(sp)//2:]
    return round(10*math.log10(sum(tail)/len(tail)) - 10*math.log10(sum(top)/len(top)), 1)
out = {}
for r in res:
    r["end"] = ending(r["file"]); nw = len(TXT[r["id"]].split()); why = []
    if not r["exact"]: why.append("misread")
    if r["dur"] > 0.75 + 0.45*nw: why.append("long")
    if not (alldb - 7 <= r["db"] <= alldb + 5): why.append("level")
    if r["rise"] is not None and r["rise"] > 2.5: why.append("rises")
    if r["end"] < -12: why.append("weak ending")
    r["why"] = why
    r["score"] = -abs(r["db"]-alldb)*0.3 - max(0, r["rise"] or 0) + (0.5 if r["var"] == "base" else 0) + min(r["end"], 0)*0.3
for pid in TXT:
    ts = sorted([r for r in res if r["id"] == pid], key=lambda r: -r["score"])
    for r in ts: print(pid, r["var"], r["seed"], r["dur"], "rise", r["rise"], "db", r["db"], "end", r["end"], r["why"], round(r["score"], 2))
    ok = [r for r in ts if not r["why"]]; b = ok[0]; alt = next((r for r in ok[1:] if r["var"] != b["var"]), ok[1] if len(ok) > 1 else None)
    out[pid] = {"text": TXT[pid], "chosen": b, "alt": alt, "n": len(ts), "passed": len(ok)}
json.dump(out, open(OUT + "/chosen.json", "w"), indent=1)
for k, v in out.items(): print("CHOSEN", k, v["chosen"]["var"], v["chosen"]["seed"], "ALT", v["alt"]["var"], v["alt"]["seed"], f'{v["passed"]}/{v["n"]}')
