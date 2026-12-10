from el import *
terms = ["deep gravelly", "gritty", "rugged", "weathered", "western narrator", "cowboy", "trucker", "blue collar", "whiskey", "gravel old", "deep documentary", "old american deep", "southern deep", "midwestern deep", "raspy narrator", "grizzled", "baritone bass", "americana", "foreman", "old timer"]
seen = {}
for t in terms:
    for extra in ("&accent=american", ""):
        try: r = get("/shared-voices?gender=male&language=en&category=professional&page_size=30" + extra + "&search=" + t.replace(" ", "%20"))
        except Exception as e: print("ERR", t, str(e)[:100]); continue
        for v in r.get("voices", []):
            v.setdefault("_terms", [])
            seen.setdefault(v["voice_id"], v)["_terms"].append(t)
BAD = ("asmr","horror","villain","santa","cartoon","wizard","pirate","meditation","anime","monster","demon","creepy","whisper","british","australian","irish","scottish","trump","morgan","eastwood","elliott","impression","impersonat","sounds like","indian","nigerian","african accent","german","russian","italian","french","spanish accent")
rows = []
for v in seen.values():
    t = (v["name"] + " " + (v.get("description") or "")).lower()
    if any(b in t for b in BAD): continue
    if (v.get("accent") or "") not in ("american", "us southern", "us midwest", "us-southern", "us-midwest", "standard", ""): continue
    rows.append(v)
rows.sort(key=lambda v: (-len(set(v["_terms"])), -(v.get("usage_character_count_1y") or 0)))
json.dump(rows, open("deep.json", "w"))
print(len(rows))
for v in rows[:70]:
    print(v["voice_id"], "|", v["name"][:46], "|", v.get("accent"), v.get("age"), v.get("descriptive"), "|", len(set(v["_terms"])), "|", (v.get("usage_character_count_1y") or 0)//1000000, "M |", (v.get("description") or "")[:170].replace("\n", " "))
