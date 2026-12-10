from narr2 import *
g.MAX_GAIN_DB = 20.0
jobs = [("chuck_miller_deep_raspy", "v_intro_1")]
top = ["sam_deep_americana", "david_deep_southern", "chuck_miller_deep_raspy", "brian_stock", "damyen_gravel_velvet", "christian_warm_documentary", "tucker_thomas_deep", "john_texas_deep_smooth"]
jobs += [(n, "v_eureka") for n in top]
for n in ["sam_deep_americana", "david_deep_southern", "chuck_miller_deep_raspy", "christian_warm_documentary"]:
    jobs += [(n, "v_intro_1", "eleven_v3", 0.5, "v3"), (n, "v_intro_1", "eleven_multilingual_v2", 0.28, "v2_lowstab")]
with cf.ThreadPoolExecutor(4) as ex: res = list(ex.map(lambda a: run(*a), jobs))
json.dump(res, open(OUT + "/metrics_pass2.json", "w"), indent=1)
for r in sorted(res, key=lambda r: (r["name"], r["clip"], r["tag"])):
    if "error" in r: print(r["name"], r["clip"], r["tag"], "ERROR", r["error"]); continue
    print(f"{r['name']:28s} {r['clip']:10s} {r['tag']:11s} f0={r['f0']:5.1f}Hz noise={r['noise']:6.1f} decay={r['decay']:4.0f}ms hf={r['hf']:6.1f} wer={r['wer']:.0%} dur={r['dur']:5.2f}s I={r['lufs']:.1f} TP={r['tp']:.1f}")
