from el import *
terms = ["natural conversational understated", "dry laid back", "low key casual", "everyman", "mechanic", "blue collar", "midwest casual", "intimate close", "thoughtful quiet", "relaxed natural dialogue", "deadpan", "soft spoken male", "realistic conversational", "guy next door", "calm natural 30s"]
seen = {}
for t in terms:
    for age in ("young", "middle_aged"):
        try: r = get("/shared-voices?gender=male&language=en&category=professional&accent=american&page_size=30&age=" + age + "&search=" + t.replace(" ", "%20"))
        except Exception as e: print("ERR", t, str(e)[:100]); continue
        for v in r.get("voices", []):
            v.setdefault("_terms", []); seen.setdefault(v["voice_id"], v)["_terms"].append(t)
BAD = ("asmr","horror","villain","santa","cartoon","wizard","pirate","meditation","anime","monster","demon","creepy","british","teen","announcer","promo","commercial","hype","energetic","upbeat","e-learning","elearning","corporate","salesman","radio","southern","cowboy","african","indian","news")
rows = [v for v in seen.values() if not any(b in (v["name"] + " " + (v.get("description") or "")).lower() for b in BAD)]
rows.sort(key=lambda v: (-len(set(v["_terms"])), -(v.get("usage_character_count_1y") or 0)))
json.dump(rows, open("player.json", "w")); print(len(rows))
for v in rows[:45]:
    print(v["voice_id"], "|", v["name"][:44], "|", v.get("age"), v.get("descriptive"), v.get("use_case"), "|", len(set(v["_terms"])), "|", (v.get("usage_character_count_1y") or 0)//1000000, "M |", (v.get("description") or "")[:180].replace("\n", " "))
