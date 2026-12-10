import takes as T
from takes import *
R2 = {
 ("v_eureka", "quick"): dict(say=T.PLAN["v_eureka"]["say"], vs={"style": 0.45, "speed": 1.07}),
 ("v_eureka", "quickctx"): dict(say=T.PLAN["v_eureka"]["say"], vs={"style": 0.45, "speed": 1.07}, nxt=" he said, with quiet, barely contained excitement."),
}
def one2(job):
    (cid, var), seed = job; p = dict(T.PLAN[cid]); p.pop("nxt", None); p.update(R2[(cid, var)]); vs = dict(BASE, **p.get("vs", {}))
    base = f"{cid}__{var}__s{seed}"; raw = f"{OUT}/takes/raw/{base}.wav"; mp3 = f"{OUT}/takes/{base}.mp3"
    try:
        tts(p["say"], "eleven_multilingual_v2", vs, seed, raw, nxt=p.get("nxt"))
        lufs, tp = master(raw, mp3, cid); vq = g.measure_vq(raw); a = analyze(raw, mp3, p["keys"])
        return dict(clip=cid, var=var, seed=seed, file=mp3, lufs=lufs, tp=tp, noise=vq["noise_db"], decay=vq["decay_ms"] or 0, hf=vq["hf"], wer=round(g.word_error_rate(p.get("ref", CLIPS[cid]["text"]), a["heard"]), 3), say=p["say"], **a)
    except Exception as e: return dict(clip=cid, var=var, seed=seed, error=str(e)[:300])
with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(one2, [(k, s) for k in R2 for s in (1, 2, 3)]))
mp = OUT + "/takes/metrics.json"; old = json.load(open(mp)); keep = [r for r in old if (r["clip"], r["var"]) not in R2]
json.dump(keep + res, open(mp, "w"), indent=1)
for r in res:
    if "error" in r: print(r["clip"], r["var"], r["seed"], "ERROR", r["error"]); continue
    ks = " ".join(f"{k[4:]}={v}" for k, v in r.items() if k.startswith("key:"))
    print(f"{r['clip']:14s} {r['var']:10s} s{r['seed']} dur={r['dur']:5.2f} wer={r['wer']:.0%} end={r['end_db']:+5.1f}dB/{r['end_st']}st last[{r.get('last_word')}]={r.get('last_db')} {ks}")
print("total spent", get("/user/subscription")["character_count"] - 118663)
