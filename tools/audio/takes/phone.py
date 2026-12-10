from direct import *
import concurrent.futures as cf
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_cast_voices/phone_takes"; os.makedirs(OUT + "/raw", exist_ok=True)
STD = {"stability": 0.5, "similarity_boost": 0.8, "style": 0.2, "use_speaker_boost": True}
ADAM = {"stability": 0.52, "similarity_boost": 0.8, "style": 0.25, "use_speaker_boost": True}
P = {
 "v_counter_1": dict(voice="lCfIptVKzlPoj4vLmTLz", vs=STD, text="That valve? Three eighty-nine. Six weeks. National backorder.", cue=" he said, bored, not looking up.", keys=["six weeks", "national backorder"]),
 "v_walt_1": dict(voice="507tTFX0IPtqFzGd1CAL", vs=STD, text="Two sets. Nine forty. Thursday. Cash.", cue=" the old machinist said, gruff and plain.", keys=["nine forty", "cash"]),
 "v_chain_1": dict(voice="XrExE9yKIg1WjnnlVkGX", vs=STD, text="We don't buy from individuals.", cue=" she said briskly, already done with the call.", keys=["individuals"]),
 "v_tier1_1": dict(voice="cuTixVvCOWFxeH3oGE9m", vs=STD, text="Send a spec sheet. We'll call you.", cue=" the receptionist said pleasantly, on autopilot.", keys=["spec sheet", "call you"]),
 "v_vance_0": dict(voice="pNInz6obpgDQGcFmaJgB", vs=ADAM, text="We've got a pallet of those. Yours won't pass either. Ship it to my attention.", cue=" he said, flat and unimpressed.", keys=["won't pass either", "my attention"]),
 "v_vance_1": dict(voice="pNInz6obpgDQGcFmaJgB", vs=ADAM, text="It's Vance. We ran it twice. I owe you an apology.", cue=" he said, quieter than before, and meaning it.", keys=["ran it twice", "apology"]),
}
def spoken(t): return re.sub(r"\$([\d,]+)", r"\1 dollars", t).replace("%", " percent")
def one(job):
    cid, var, seed = job; p = P[cid]; base = f"{cid}__{var}__s{seed}"; raw = f"{OUT}/raw/{base}.wav"; mp3 = f"{OUT}/{base}.mp3"
    try:
        tts(p["text"], "eleven_multilingual_v2", p["vs"], seed, raw, voice=p["voice"], nxt=p["cue"] if var == "cue" else None)
        lufs, tp = g.master_voice(raw, mp3, {"id": cid}, {"phone_eq": True}, MAN["targets"])
        clean = f"{OUT}/raw/{base}__clean.mp3"; master(raw, clean, cid)
        vq = g.measure_vq(raw); a = analyze(raw, clean, p["keys"])
        return dict(clip=cid, var=var, seed=seed, file=mp3, lufs=lufs, tp=tp, noise=vq["noise_db"], decay=vq["decay_ms"] or 0, **a)
    except Exception as e: return dict(clip=cid, var=var, seed=seed, error=str(e)[-250:])
jobs = [(c, v, s) for c in P for v in ("plain", "cue") for s in (1, 2, 3)]
with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(one, jobs))
json.dump(res, open(OUT + "/metrics.json", "w"), indent=1)
for r in res:
    if "error" in r: print(r["clip"], r["var"], r["seed"], "ERROR", r["error"]); continue
    ks = " ".join(f"{k[4:]}={v}" for k, v in r.items() if k.startswith("key:"))
    print(f"{r['clip']:12s} {r['var']:5s} s{r['seed']} dur={r['dur']:5.2f} f0={r['f0']:5.1f} noise={r['noise']:6.1f} I={r['lufs']:.1f} TP={r['tp']:.1f} end={r['end_db']:+5.1f}/{r['end_st']} {ks} | {r['heard']}")
print("total spent", get("/user/subscription")["character_count"] - 118663)
