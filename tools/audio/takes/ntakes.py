import sys, json, os
from direct import *
import concurrent.futures as cf
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_narrator_us/david_past_tense"; os.makedirs(OUT + "/takes/raw", exist_ok=True)
BASE = {"stability": 0.40, "similarity_boost": 0.8, "style": 0.30, "use_speaker_boost": True}
P = lambda text, say, nxt, keys: dict(text=text, say=say, nxt=nxt, keys=keys)
PLAN = {
 "n_open": P("They let you go on a Friday. By Saturday the car was leaking too.", "They let you go on a Friday. By Saturday... the car was leaking too.", " he said, unhurried and flat, remembering.", ["on a friday", "leaking too"]),
 "n_wait": P("You had an hour to sit there. Mostly you thought about money.", "You had an hour to sit there. Mostly... you thought about money.", " he said, dry and slow.", ["an hour", "about money"]),
 "n_found": P("Most men would've bought the part. You went and found a thermometer.", "Most men would've bought the part. You went, and found a thermometer.", " he said, with a little pride.", ["bought the part", "a thermometer"]),
 "n_day1": P("You went in that night with a number on a piece of tape.", "You went in that night, with a number on a piece of tape.", " he said, quieter.", ["that night", "piece of tape"]),
 "n_proto1": P("Your father used to say the first one always leaks.", "Your father used to say... the first one always leaks.", " he said warmly, with a half smile.", ["your father", "always leaks"]),
 "n_proto2": P("The second one taught you more than the first.", "The second one taught you more than the first.", " he said evenly.", ["second one", "than the first"]),
 "n_day2": P("Nine hundred forty dollars was most of what they paid you to leave.", "Nine hundred forty dollars was most of what they paid you... to leave.", " he said plainly, without self-pity.", ["nine hundred forty dollars", "to leave"]),
 "n_days": P("Three days is a long time with nowhere to be.", "Three days is a long time... with nowhere to be.", " he said slowly.", ["three days", "nowhere to be"]),
 "n_ring": P("The phone rang at six-forty on Tuesday morning.", "The phone rang at six-forty, on Tuesday morning.", " he said, low, a little tense.", ["the phone rang", "tuesday morning"]),
 "n_eureka": P("Eighty-two degrees, same as the old one. Only this one would last.", "Eighty-two degrees. Same as the old one. Only this one... would last.", " he said, low and certain.", ["eighty-two degrees", "would last"]),
 "n_sent": P("You sent it off with the numbers in the box. Then you waited.", "You sent it off with the numbers in the box... Then you waited.", " he said quietly.", ["in the box", "you waited"]),
 "n_close": P("Twelve units. It wasn't much. It was the first order you ever had.", "Twelve units. It wasn't much. It was the first order you ever had.", " he said, warm and restrained.", ["twelve units", "first order you ever had"]),
}
def one(job):
    cid, var, seed = job; p = PLAN[cid]
    base = f"{cid}__{var}__s{seed}"; raw = f"{OUT}/takes/raw/{base}.wav"; mp3 = f"{OUT}/takes/{base}.mp3"
    try:
        tts(p["say"], "eleven_multilingual_v2", BASE, seed, raw, nxt=p["nxt"] if var == "context" else None)
        lufs, tp = master(raw, mp3, cid); vq = g.measure_vq(raw); a = analyze(raw, mp3, p["keys"])
        return dict(clip=cid, var=var, seed=seed, file=mp3, raw=raw, lufs=lufs, tp=tp, noise=vq["noise_db"], decay=vq["decay_ms"] or 0, hf=vq["hf"], wer=round(g.word_error_rate(p["text"], a["heard"]), 3), **a)
    except Exception as e: return dict(clip=cid, var=var, seed=seed, error=str(e)[:300])
if __name__ == "__main__":
    only = sys.argv[1:] or list(PLAN)
    seeds = tuple(int(x) for x in os.environ.get("SEEDS", "1,2,3").split(","))
    jobs = [(c, v, s) for c in only for v in ("punct", "context") for s in seeds]
    before = get("/user/subscription")["character_count"]
    with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(one, jobs))
    mp = OUT + "/takes/metrics.json"; old = json.load(open(mp)) if os.path.exists(mp) else []
    keep = {(r["clip"], r["var"], r["seed"]) for r in res}
    json.dump([r for r in old if (r["clip"], r["var"], r["seed"]) not in keep] + res, open(mp, "w"), indent=1)
    for r in res:
        if "error" in r: print(r["clip"], r["var"], r["seed"], "ERROR", r["error"]); continue
        ks = " ".join(f"{k[4:]}={v}" for k, v in r.items() if k.startswith("key:"))
        print(f"{r['clip']:9s} {r['var']:7s} s{r['seed']} dur={r['dur']:5.2f} noise={r['noise']:6.1f} wer={r['wer']:.0%} end={r['end_db']:+5.1f}dB/{r['end_st']}st last[{r.get('last_word')}]={r.get('last_db')} {ks}")
    after = get("/user/subscription")["character_count"]
    print("this run", after - before, "total spent", after - 118663)
