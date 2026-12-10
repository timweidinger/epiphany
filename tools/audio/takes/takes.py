from direct import *
import concurrent.futures as cf, sys
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_narrator_us/david_directed"; os.makedirs(OUT + "/takes/raw", exist_ok=True)
BASE = {"stability": 0.40, "similarity_boost": 0.8, "style": 0.30, "use_speaker_boost": True}
PLAN = {
 "v_intro_1": dict(say="Every great factory starts as a stubborn hunch, on a scarred wooden bench. Eleven-thirty at night. A leaky radiator hose. A cold engine block. And an idea that refused to let you sleep.",
   nxt=" he said, low and steady, like a man who has told this story before.", keys=["stubborn hunch", "refused to let you sleep"]),
 "v_intro_2": dict(say="Twenty machined parts. Zero electronics. A passive, wax-actuated bypass valve that locks out cold coolant until the engine hits eighty-two degrees. Step up to the bench, and build the first ThermoLock-82.",
   nxt=" he said, firm and sure.", keys=["zero electronics", "eighty-two"]),
 "v_sub_b": dict(say="Housing seated, and ports sealed. Now, press the brass wax thermal cartridge. Copper-blended paraffin does the work no computer needs to touch.",
   nxt=" he said, steady and matter-of-fact.", keys=["thermal cartridge", "no computer needs to touch"]),
 "v_sub_c": dict(say="Core locked. Next, the 316L stainless spool, calibrated thirty-newton return spring, and the mechanical, fail-safe relief disc.",
   nxt=" he said, steady and matter-of-fact.", keys=["core locked", "relief disc"]),
 "v_sub_d": dict(say="Seal the dome cap, and torque all three stainless bolts to spec. Precision here is the difference between a prototype... and a leak.",
   nxt=" he said, firm and exact.", keys=["to spec", "a leak"]),
 "v_eureka": dict(say="Eighty-two degrees. The wax strokes clean. The bypass seals shut. And cold-start fuel loss drops... thirteen percent, on the first run. It works. It actually works!",
   nxt=" he said, with quiet, barely contained excitement.", keys=["thirteen percent", "actually works"], vs={"style": 0.45}),
 "v_ship": dict(say="Pack the prototype in foam, seal the box, and ship it overnight to Meridian Auto, in Detroit. Then get some sleep. Tomorrow changes everything.",
   nxt=" he said, with pride and resolve.", keys=["meridian auto", "changes everything"]),
 "v_morning_ring": dict(say="Six-forty in the morning. Nobody calls a garage phone at dawn... unless the dyno numbers made someone spill their coffee. Answer it.",
   nxt=" he said, tense with anticipation.", keys=["spill their coffee", "answer it"]),
 "v_after_call": dict(say="Twelve production units in five days, at one hundred forty-five dollars each. You are no longer just tinkering in a garage. You have a purchase order. Order your parts kits, build the batch, and scale from this bench... to a factory floor.",
   nxt=" he said, satisfied, feeling the weight of what comes next.", keys=["purchase order", "factory floor"]),
}
def one(job):
    cid, var, seed = job; p = PLAN[cid]; vs = dict(BASE, **p.get("vs", {}))
    base = f"{cid}__{var}__s{seed}"; raw = f"{OUT}/takes/raw/{base}.wav"; mp3 = f"{OUT}/takes/{base}.mp3"
    try:
        tts(p["say"], "eleven_multilingual_v2", vs, seed, raw, nxt=p["nxt"] if var == "context" else None)
        lufs, tp = master(raw, mp3, cid); vq = g.measure_vq(raw); a = analyze(raw, mp3, p["keys"])
        return dict(clip=cid, var=var, seed=seed, file=mp3, lufs=lufs, tp=tp, noise=vq["noise_db"], decay=vq["decay_ms"] or 0, hf=vq["hf"], wer=round(g.word_error_rate(CLIPS[cid]["text"], a["heard"]), 3), **a)
    except Exception as e: return dict(clip=cid, var=var, seed=seed, error=str(e)[:300])
if __name__ == "__main__":
    only = sys.argv[1:] or list(PLAN)
    jobs = [(c, v, s) for c in only for v in ("punct", "context") for s in (1, 2, 3)]
    with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(one, jobs))
    mp = OUT + "/takes/metrics.json"; old = [r for r in (json.load(open(mp)) if os.path.exists(mp) else []) if r["clip"] not in only]
    json.dump(old + res, open(mp, "w"), indent=1)
    for r in res:
        if "error" in r: print(r["clip"], r["var"], r["seed"], "ERROR", r["error"]); continue
        ks = " ".join(f"{k[4:]}={v}" for k, v in r.items() if k.startswith("key:"))
        print(f"{r['clip']:14s} {r['var']:7s} s{r['seed']} dur={r['dur']:5.2f} f0={r['f0']:5.1f} noise={r['noise']:6.1f} dec={r['decay']:3.0f} wer={r['wer']:.0%} end={r['end_db']:+5.1f}dB/{r['end_st']}st last[{r.get('last_word')}]={r.get('last_db')} {ks}")
    print("total spent", get("/user/subscription")["character_count"] - 118663)
