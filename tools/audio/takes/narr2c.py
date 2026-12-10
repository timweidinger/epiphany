from narr2 import *
import shutil
g.MAX_GAIN_DB = 20.0
res = [run(n, "v_eureka", "eleven_v3", 0.5, "v3") for n in ("chuck_miller_deep_raspy", "christian_warm_documentary")]
for r in res: print({k: r.get(k) for k in ("name", "f0", "noise", "decay", "hf", "wer", "dur", "error")})
T = OUT + "/top4"; os.makedirs(T, exist_ok=True)
picks = [("1_sam_deep_americana", "sam_deep_americana", "v2"), ("2_chuck_miller_deep_raspy", "chuck_miller_deep_raspy", "v3"), ("3_christian_warm_documentary", "christian_warm_documentary", "v3"), ("4_david_deep_southern", "david_deep_southern", "v2")]
for label, n, tag in picks:
    for cid in ("v_intro_1", "v_eureka"):
        shutil.copy(f"{OUT}/{n}__{cid}__{tag}.mp3", f"{T}/{label}__{cid}.mp3")
print(sorted(os.listdir(T)))
print("total spent", get("/user/subscription")["character_count"] - 118663)
