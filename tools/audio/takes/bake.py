from direct import *
import concurrent.futures as cf
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_narrator_us/david_directed/bakeoff"; os.makedirs(OUT + "/raw", exist_ok=True)
V2 = {"stability": 0.40, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True}
V3 = {"stability": 0.5, "similarity_boost": 0.8}
T = CLIPS["v_eureka"]["text"]
SAY = {
 "v2_plain": ("eleven_multilingual_v2", V2, T),
 "v2_punct": ("eleven_multilingual_v2", V2, "Eighty-two degrees. The wax strokes clean. The bypass seals shut. And cold-start fuel loss drops... thirteen percent, on the first run. It works. It actually works!"),
 "v3_plain": ("eleven_v3", V3, T),
 "v3_tags": ("eleven_v3", V3, "[low, contained excitement] Eighty-two degrees. [quickening] The wax strokes clean, the bypass seals shut, and cold-start fuel loss drops... THIRTEEN percent on the first run. [firm] It works. [quiet disbelief, firm] It ACTUALLY works."),
 "v4_plain": ("eleven_v4", V3, T),
 "v4_tags": ("eleven_v4", V3, "[low, contained excitement] Eighty-two degrees. [quickening] The wax strokes clean, the bypass seals shut, and cold-start fuel loss drops... THIRTEEN percent on the first run. [firm] It works. [quiet disbelief, firm] It ACTUALLY works."),
}
KEYS = ["thirteen percent", "actually works"]
def one(job):
    tag, seed = job; model, vs, text = SAY[tag]
    raw = f"{OUT}/raw/v_eureka__{tag}__s{seed}.wav"; mp3 = f"{OUT}/v_eureka__{tag}__s{seed}.mp3"
    try:
        tts(text, model, vs, seed, raw); lufs, tp = master(raw, mp3); vq = g.measure_vq(raw); a = analyze(raw, mp3, KEYS)
        return dict(tag=tag, seed=seed, noise=vq["noise_db"], decay=vq["decay_ms"] or 0, hf=vq["hf"], wer=round(g.word_error_rate(T, a["heard"]), 2), **a)
    except Exception as e: return dict(tag=tag, seed=seed, error=str(e)[:300])
with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(one, [(t, s) for t in SAY for s in (1, 2, 3)]))
json.dump(res, open(OUT + "/metrics.json", "w"), indent=1)
for r in res:
    if "error" in r: print(r["tag"], r["seed"], "ERROR", r["error"]); continue
    print(f"{r['tag']:9s} s{r['seed']} dur={r['dur']:5.2f} f0={r['f0']:5.1f} noise={r['noise']:6.1f} decay={r['decay']:3.0f} wer={r['wer']:.0%} end={r['end_db']:+5.1f}dB/{r['end_st']}st last[{r.get('last_word')}]={r.get('last_db')} 13%={r['key:thirteen percent']} actually={r['key:actually works']}")
print("total spent", get("/user/subscription")["character_count"] - 118663)
