# Casting search for the longer plant opening (ACT1_STORY.md 14.1). Free: it searches the voice library and
# measures each candidate's public preview clip (pitch, noise floor); no text to speech, no credits.
# Usage: python3 tools/audio/takes/plant_cast.py
import json, os, statistics, urllib.request
from el import *
from f0 import pcm16k, frame_pitch
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_plant_cast"; os.makedirs(OUT + "/previews", exist_ok=True)
B = "language=en&page_size=30"
Q = {
 "stan": ["gender=male&age=middle_aged&accent=american&use_cases=conversational", "gender=male&age=middle_aged&search=hearty", "gender=male&age=middle_aged&search=raspy", "gender=male&age=middle_aged&search=funny", "gender=male&age=middle_aged&search=chicago", "gender=male&age=middle_aged&search=boston"],
 "devon": ["gender=male&age=young&use_cases=conversational&accent=american", "gender=male&age=young&search=energetic%20casual", "gender=male&age=young&search=friendly%20upbeat%20natural"],
 "marek": ["gender=male&age=old&accent=american&use_cases=conversational", "gender=male&age=old&search=grumpy", "gender=male&age=old&search=dry", "gender=male&age=old&search=polish", "gender=male&age=old&search=calm", "gender=male&age=old&search=grandpa"],
 "hector": ["gender=male&age=middle_aged&search=latino%20soft", "gender=male&age=middle_aged&search=mexican%20american", "gender=male&age=middle_aged&search=hispanic%20calm", "gender=male&age=middle_aged&search=hispanic"],
 "glen": ["gender=male&age=middle_aged&accent=american&use_cases=informative_educational", "gender=male&age=middle_aged&search=professional", "gender=male&age=middle_aged&search=business", "gender=male&age=middle_aged&search=friendly%20warm"],
}
# Already in the game: David, Jason, Roger, Adam (Arthur), Drew, Rusty Malone (Walt), Matilda, Clara, Bill, Cliff, Sloane, Reid, Mike (Dale), Claire (Linda)
USED = {"0hh7H4ZVAtaGpm1VZyEN","FmtiHEcHpocK7YiZwa46","CwhRBWXzGAHq8TQ4Fs17","pNInz6obpgDQGcFmaJgB","lCfIptVKzlPoj4vLmTLz","507tTFX0IPtqFzGd1CAL","XrExE9yKIg1WjnnlVkGX","cuTixVvCOWFxeH3oGE9m","pqHfZKP75CvOlQylNhV4","lFBWqzBMUNR1xG2cyvq0","m8AHWg36LJTQWKmfeGVv","wrHdxd5OU8KhX2yo1gWt","kSSJYNGo5Kev6qgwVloV","umwdC76NumBsGtudno3p"}
BAD = ("asmr","horror","villain","santa","cartoon","trailer","wizard","pirate","meditation","anime","monster","demon","creepy","whisper","british","australian","scottish","irish","indian","news","podcast host","audiobook","narrat")
def measure(path):
    x = pcm16k(path); ps = [p for i in range(0, len(x) - 640, 640) if (p := frame_pitch(x[i:i+640]))]
    vq = g.measure_vq(path)
    return (round(statistics.median(ps)) if ps else None), vq["noise_db"], vq["decay_ms"]
res = {}
for role, ql in Q.items():
    seen = {}
    for q in ql:
        try: r = get(f"/shared-voices?{B}&{q}")
        except Exception as e: print("ERR", q, str(e)[:100]); continue
        for v in r.get("voices", []):
            t = (v["name"] + " " + (v.get("description") or "") + " " + (v.get("accent") or "")).lower()
            if v["voice_id"] in USED or any(b in t for b in BAD) or not v.get("preview_url"): continue
            seen.setdefault(v["voice_id"], v)
    rows = sorted(seen.values(), key=lambda v: -(v.get("usage_character_count_1y") or 0))[:10]
    res[role] = []
    print("\n##", role)
    for v in rows:
        p = f"{OUT}/previews/{role}__{v['voice_id']}.mp3"
        try:
            if not os.path.exists(p): urllib.request.urlretrieve(v["preview_url"], p)
            f0, noise, decay = measure(p)
        except Exception as e: f0 = noise = decay = None
        row = dict(id=v["voice_id"], name=v["name"], accent=v.get("accent"), age=v.get("age"), desc=(v.get("description") or "")[:140].replace("\n", " "), f0=f0, noise=noise, decay=decay, uses_1y_M=(v.get("usage_character_count_1y") or 0) // 1000000)
        res[role].append(row)
        print(f"  {v['voice_id']} | {v['name'][:40]:40s} | {v.get('accent')} | f0={f0} noise={noise} decay={decay} | {row['uses_1y_M']}M | {row['desc'][:90]}")
json.dump(res, open(OUT + "/search.json", "w"), indent=1)
