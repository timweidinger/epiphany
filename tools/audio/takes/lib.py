from el import *
seen = {}
qs = [
 "gender=male&accent=american&language=en&category=professional&use_cases=narrative_story&page_size=30",
 "gender=male&accent=american&language=en&category=professional&use_cases=informative_educational&page_size=30",
 "gender=male&language=en&category=professional&search=documentary%20narrator%20american&page_size=30",
 "gender=male&language=en&category=professional&search=midwest&page_size=30",
 "gender=male&accent=us-midwest&language=en&page_size=30",
]
for q in qs:
    try:
        r = get("/shared-voices?" + q)
    except Exception as e:
        print("ERR", q, e); continue
    for v in r.get("voices", []):
        seen.setdefault(v["voice_id"], v)
rows = sorted(seen.values(), key=lambda v: -(v.get("usage_character_count_1y") or 0))
json.dump(rows, open("lib.json", "w"))
for v in rows[:60]:
    print(v["voice_id"], "|", v["name"][:55], "|", v.get("accent"), v.get("age"), v.get("use_case"), v.get("descriptive"), "| hq" if "eleven_multilingual_v2" in (v.get("verified_languages") and [x.get("model_id") for x in v["verified_languages"]] or []) else "|", "| 1y", (v.get("usage_character_count_1y") or 0)//1000000, "M | free" if v.get("free_users_allowed") else "|", "|", (v.get("description") or "")[:150].replace("\n", " "))
