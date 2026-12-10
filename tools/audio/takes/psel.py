import json, statistics, sys
sys.argv = sys.argv[:1]
import ptakes as P
OUT = P.OUT; res = json.load(open(OUT + "/metrics.json"))
alldb = statistics.median(r["db"] for r in res if r["id"] in P.L)
print("voice median speech level", alldb)
def gate(r):
    pid = r["id"]; why = []
    if pid in P.SOUNDS:
        if r["dur"] > 1.4: why.append("long")
        if r["dur"] < 0.3: why.append("empty")
        if any(w for w in P.g.norm_words(r["heard"].split("]")[-1])): why.append("spoke a word: " + r["heard"])
        return why
    text, tag, intent = P.L[pid]; nw = len(text.split())
    if not r["exact"]: why.append("misread: " + r["heard"])
    if r["dur"] > 0.75 + 0.45 * nw: why.append("long")
    if r["db"] < alldb - 7: why.append("too quiet")
    if r["db"] > alldb + 5: why.append("too loud")
    if intent == "rise" and (r["rise"] is None or r["rise"] < 1.5): why.append("does not rise")
    if intent == "flat" and nw == 1:
        if r["heard"].strip().endswith("?"): why.append("rises like a question")
    elif intent == "flat" and r["rise"] is not None and r["rise"] > 2.5: why.append("rises like a question")
    return why
def score(r):
    pid = r["id"]
    if pid in P.SOUNDS: return -abs(r["dur"] - 0.6) - (0 if pid != "p_exhale" else abs(r["db"] + 22) * 0.1)
    intent = P.L[pid][2]; s = -abs(r["db"] - alldb) * 0.3
    if intent == "rise": s += min(r["rise"], 6)
    elif r["rise"] is not None: s -= max(0, r["rise"]) * (1 if len(P.L[pid][0].split()) > 1 else 0.5)
    if pid == "p_eureka_82": s += (alldb - r["db"]) * 0.6 + (2 if r["var"] == "directed" else 0)
    if pid in ("p_stuck_a", "p_stuck_b", "p_this_early", "p_wait_a_second") and r["var"] == "directed": s += 1.5
    if r["var"] == "base": s += 0.5
    return s
chosen = {}; fails = []
for pid in list(P.L) + list(P.SOUNDS):
    ts = [r for r in res if r["id"] == pid]; ok = sorted([r for r in ts if not gate(r)], key=score, reverse=True)
    if not ok: fails.append(pid); print("NO PASS", pid, [(r["var"], r["seed"], gate(r), r["dur"], r["rise"], r["db"]) for r in ts]); continue
    b = ok[0]; alt = next((r for r in ok[1:] if r["var"] != b["var"]), None)
    chosen[pid] = {"chosen": b, "alt": alt, "n": len(ts), "passed": len(ok)}
    print(f"{pid:20s} {len(ok)}/{len(ts)} chosen {b['var']:8s} s{b['seed']} dur={b['dur']:.2f} rise={b['rise']} db={b['db']} | alt {alt and (alt['var'], alt['seed'], alt['dur'], alt['rise'])} | rejected {[(r['var'][0] + str(r['seed']), gate(r)[0][:28]) for r in ts if gate(r)]}")
json.dump(chosen, open(OUT + "/chosen.json", "w"), indent=1); print("fails", fails)
