import sys, json, os
from direct import *
import concurrent.futures as cf
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_narrator_us/david_hints"; os.makedirs(OUT + "/takes/raw", exist_ok=True)
VS = {"stability": 0.50, "similarity_boost": 0.8, "style": 0.15, "use_speaker_boost": True}
HERE = os.path.dirname(os.path.abspath(__file__))
LINES = {**json.load(open(os.path.join(HERE, "lines.json"))), **json.load(open(os.path.join(HERE, "popup_lines.json")))}
CUE = " he said quietly, close and helpful."
def one(job):
    cid, var, seed = job; text = LINES[cid]
    base = f"{cid}__{var}__s{seed}"; raw = f"{OUT}/takes/raw/{base}.wav"; mp3 = f"{OUT}/takes/{base}.mp3"
    try:
        tts(text, "eleven_multilingual_v2", VS, seed, raw, nxt=CUE if var == "context" else None)
        lufs, tp = master(raw, mp3, cid); vq = g.measure_vq(raw); a = analyze(raw, mp3, [])
        return dict(clip=cid, var=var, seed=seed, file=mp3, raw=raw, lufs=lufs, tp=tp, noise=vq["noise_db"], wer=round(g.word_error_rate(text, a["heard"]), 3), **a)
    except Exception as e: return dict(clip=cid, var=var, seed=seed, error=str(e)[:300])
if __name__ == "__main__":
    var = os.environ.get("VAR", "punct"); seed = int(os.environ.get("SEED", "1"))
    only = sys.argv[1:] or list(LINES)
    before = get("/user/subscription")["character_count"]
    with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(one, [(c, var, seed) for c in only]))
    mp = OUT + "/takes/metrics.json"; old = json.load(open(mp)) if os.path.exists(mp) else []
    keep = {(r["clip"], r["var"], r["seed"]) for r in res}
    json.dump([r for r in old if (r["clip"], r["var"], r["seed"]) not in keep] + res, open(mp, "w"), indent=1)
    for r in res:
        if "error" in r: print(r["clip"], "ERROR", r["error"]); continue
        print(f"{r['clip']:16s} {r['var']} s{r['seed']} dur={r['dur']:4.2f} noise={r['noise']:6.1f} wer={r['wer']:.0%} end={r['end_db']:+5.1f}dB/{r['end_st']}st last[{r.get('last_word')}]={r.get('last_db')} heard={r['heard']}")
    after = get("/user/subscription")["character_count"]
    print("this run", after - before, "total spent", after - 118663)
