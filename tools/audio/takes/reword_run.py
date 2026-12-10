import sys, os, json, statistics, concurrent.futures as cf
sys.argv = sys.argv[:1]
import ptakes as P
OLD = json.load(open(P.OUT + "/metrics.json"))
alldb = statistics.median(r["db"] for r in OLD if r["id"] in P.L)
P.OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_player_voice/takes_reword"; os.makedirs(P.OUT + "/raw", exist_ok=True)
P.L["p_cant_read"] = ("Stamp's worn off.", "muttering, squinting at it", "flat")
P.L["p_binding"] = ("It drags.", "a diagnosis", "flat")
before = P.get("/user/subscription")["character_count"]
jobs = [(pid, v, s) for pid in ("p_cant_read", "p_binding") for v in ("base", "directed") for s in range(1, 5)]
with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(P.one, jobs))
json.dump(res, open(P.OUT + "/metrics.json", "w"), indent=1)
print("median db", alldb)
for r in res: print({k: r.get(k) for k in ("id","var","seed","dur","rise","db","heard","exact","error")})
print("counter before", before, "spent since start", before - 118663)
