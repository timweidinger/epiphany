# Studio-clean casting search for one plant role. Free: voice library search plus each public preview,
# no text to speech, no credits. Keeps only previews whose floor inside speech sits at least 65 dB under
# the speech level (David's lines sit about 81 dB under, Roger's about 72), with normal energy above 8 kHz
# (not band-limited) and a short room decay.
# Usage: python3 tools/audio/takes/recast_clean.py hector|marek
import json, os, sys, urllib.request
from el import *
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../proofs"))
from plant_studio_qc import pcm, frames, db  # noqa: E402
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_plant_cast"
# Same exclusions as plant_cast.py (which runs its search on import)
USED = {"0hh7H4ZVAtaGpm1VZyEN","FmtiHEcHpocK7YiZwa46","CwhRBWXzGAHq8TQ4Fs17","pNInz6obpgDQGcFmaJgB","lCfIptVKzlPoj4vLmTLz","507tTFX0IPtqFzGd1CAL","XrExE9yKIg1WjnnlVkGX","cuTixVvCOWFxeH3oGE9m","pqHfZKP75CvOlQylNhV4","lFBWqzBMUNR1xG2cyvq0","m8AHWg36LJTQWKmfeGVv","wrHdxd5OU8KhX2yo1gWt","kSSJYNGo5Kev6qgwVloV","umwdC76NumBsGtudno3p"}
BAD = ("asmr","horror","villain","santa","cartoon","trailer","wizard","pirate","meditation","anime","monster","demon","creepy","whisper","british","australian","scottish","irish","indian","news","podcast host","audiobook","narrat")
USED |= {"qA5SHJ9UjGlW2QwXWR7w", "h2I5OFX58E5TL5AitYwR", "xsSg7GkDPDhaGZpbKOLn", "6qLJLqdzRE6t7bBteQDJ", "x5jKBpAQmZ4pPWHh3xl6"}  # plant cast and the voice being replaced
Q = {"hector": ["gender=male&age=middle_aged&search=latino%20soft", "gender=male&age=middle_aged&search=mexican%20american", "gender=male&age=middle_aged&search=hispanic%20calm", "gender=male&age=middle_aged&search=hispanic"], "marek": ["gender=male&age=old&accent=american&use_cases=conversational", "gender=male&age=old&search=grumpy", "gender=male&age=old&search=dry", "gender=male&age=old&search=polish", "gender=male&age=old&search=calm", "gender=male&age=old&search=grandpa"]}
EXTRA = {"hector": ["gender=male&age=middle_aged&search=latino", "gender=male&age=middle_aged&search=hispanic%20american",
                    "gender=male&age=middle_aged&search=mexican", "gender=male&age=middle_aged&search=puerto%20rican",
                    "gender=male&age=middle_aged&search=spanish%20accent", "gender=male&age=middle_aged&search=chicano"],
         "marek": ["gender=male&age=old&search=eastern%20european", "gender=male&age=old&search=russian", "gender=male&age=old&search=ukrainian",
                   "gender=male&age=old&search=czech", "gender=male&age=old&search=german%20accent", "gender=male&age=old&search=deep%20slow",
                   "gender=male&age=middle_aged&search=polish", "gender=male&age=middle_aged&search=eastern%20european"]}


def floor_hf(path):
    x = pcm(path, 44100); hop = 882; pw = frames(x, hop); dbs = [db(p) for p in pw]
    loud = sorted(dbs)[int(len(dbs) * 0.95)]; sp = [i for i, d in enumerate(dbs) if d > loud - 30]
    inside = sorted(dbs[sp[0]:sp[-1]])
    hf = pcm(path, 44100, "highpass=f=8000:p=2,highpass=f=8000:p=2")
    hf_db = db(sum(hf[i * hop + j] ** 2 for i in sp for j in range(hop) if i * hop + j < len(hf))) - db(sum(pw[i] * hop for i in sp))
    return round(inside[int(len(inside) * 0.05)] - loud, 1), round(hf_db, 1)


role = sys.argv[1]
seen = {}
for q in Q[role] + EXTRA.get(role, []):
    try: r = get(f"/shared-voices?language=en&page_size=100&{q}")
    except Exception as e: print("ERR", q, str(e)[:100]); continue
    for v in r.get("voices", []):
        t = (v["name"] + " " + (v.get("description") or "") + " " + (v.get("accent") or "")).lower()
        if v["voice_id"] in USED or any(b in t for b in BAD) or not v.get("preview_url"): continue
        seen.setdefault(v["voice_id"], v)
rows = []
for v in sorted(seen.values(), key=lambda v: -(v.get("usage_character_count_1y") or 0))[:60]:
    p = f"{OUT}/previews/{role}__{v['voice_id']}.mp3"
    try:
        if not os.path.exists(p): urllib.request.urlretrieve(v["preview_url"], p)
        fl, hf = floor_hf(p); decay = g.measure_vq(p)["decay_ms"]
    except Exception as e:
        print("skip", v["voice_id"], str(e)[:80]); continue
    rows.append(dict(id=v["voice_id"], name=v["name"], accent=v.get("accent"), floor_rel=fl, hf_db=hf, decay=decay,
                     uses_1y_M=(v.get("usage_character_count_1y") or 0) // 1000000, desc=(v.get("description") or "")[:120].replace("\n", " ")))
clean = [r for r in rows if r["floor_rel"] <= -65 and -34 <= r["hf_db"] <= -16 and (r["decay"] or 0) <= 120]
json.dump({"all": rows, "clean": clean}, open(f"{OUT}/recast_{role}.json", "w"), indent=1)
for r in sorted(clean, key=lambda r: r["floor_rel"]):
    print(f"{r['id']} | {r['name'][:38]:38s} | {r['accent']} | floor {r['floor_rel']} hf {r['hf_db']} decay {r['decay']} | {r['uses_1y_M']}M | {r['desc'][:80]}")
print(f"{len(clean)} clean of {len(rows)} measured")
