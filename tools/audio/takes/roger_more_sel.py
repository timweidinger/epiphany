# Picks one take per line for roger_more.py with psel.py's gates, and writes chosen.json and the
# list of lines that need a retake. Usage: python3 tools/audio/takes/roger_more_sel.py
import json, re
import roger_more as M
P = M.P
OUT = P.OUT; res = [r for r in json.load(open(OUT + "/metrics.json")) if "error" not in r]
ALLDB = -17.65  # Roger's median speech level across the shipped takes, as in reword_sel.py
# Speech-to-text writes these spoken numbers as digits, which norm_words reads differently.
NUM = [(r"\$?2,?400", "twenty-four hundred"), (r"\$?3\.89|\$?389", "three eighty-nine"), (r"10,?000", "ten thousand")]
def exact(r):
    heard = r["heard"]
    for pat, words in NUM: heard = re.sub(pat, words, heard)
    # "résumé" counts as "resume"; "should've" sounds the same as "should have"; "vise" as "vice"
    norm = lambda t: P.g.norm_words(t.lower().replace("é", "e").replace("'ve", " have").replace("vice", "vise"))
    return norm(heard) == norm(M.MORE[r["id"]][0])
def gate(r):
    text, tag, intent = M.MORE[r["id"]]; nw = len(text.split()); why = []
    # psel.py's length limit, counting each part of a hyphenated word and allowing 0.5 s for each
    # pause the line writes in (a full stop or comma before its end).
    spoken = len(text.replace("-", " ").split()); pauses = len(re.findall(r"[.,?](?=.)", text.strip()))
    if not exact(r): why.append("misread: " + r["heard"])
    if r["dur"] > 0.75 + 0.45 * spoken + 0.5 * pauses: why.append("long")
    if r["db"] < ALLDB - 7: why.append("too quiet")
    if r["db"] > ALLDB + 5: why.append("too loud")
    # verify flags room decay over 180 ms on clips of 2.5 s or longer
    if r["dur"] >= 2.5:
        vq = P.g.measure_vq(f"{OUT}/raw/{r['id']}__{r['var']}__s{r['seed']}.wav")
        if vq["decay_ms"] is not None and vq["decay_ms"] > 180: why.append(f"room decay {vq['decay_ms']} ms")
    if intent == "rise" and (r["rise"] is None or r["rise"] < 1.5): why.append("does not rise")
    # When every sentence is one word ("Good. Next."), the pitch step between the words is not a question
    # lilt, so judge by speech-to-text's punctuation, as psel.py does for one-word lines.
    one_word = all(len(x.split()) == 1 for x in re.split(r"[.?!]", text) if x.strip())
    if intent == "flat" and one_word and "?" in r["heard"]: why.append("rises like a question")
    elif intent == "flat" and not one_word and r["rise"] is not None and r["rise"] > 2.5: why.append("rises like a question")
    return why
def score(r):
    intent = M.MORE[r["id"]][2]; s = -abs(r["db"] - ALLDB) * 0.3
    if intent == "rise": s += min(r["rise"], 6)
    elif r["rise"] is not None: s -= max(0, r["rise"])
    if r["var"] == "base": s += 0.5
    if r["id"] in ("p_look_car", "p_quiet_11") and r["var"] == "directed": s += 1.5  # epi-story's reading notes
    return s
chosen = {}; retake = []
for pid in M.MORE:
    ts = [r for r in res if r["id"] == pid]; ok = sorted([r for r in ts if not gate(r)], key=score, reverse=True)
    if not ok: retake.append(pid); print("NO PASS", pid, [(r["var"][0] + str(r["seed"]), gate(r)) for r in ts]); continue
    b = ok[0]; chosen[pid] = {"chosen": b, "n": len(ts), "passed": len(ok)}
    print(f"{pid:18s} {len(ok)}/{len(ts)} {b['var']:8s} s{b['seed']} dur={b['dur']:.2f} rise={b['rise']} db={b['db']}")
json.dump(chosen, open(OUT + "/chosen.json", "w"), indent=1)
print(len(chosen), "chosen; retake:", " ".join(retake))
