import sys, json
from el import *
qs = {
 "dale": ["gender=male&age=middle_aged&accent=american&language=en&use_cases=conversational&page_size=40",
          "gender=male&language=en&search=gruff%20midwest&page_size=30",
          "gender=male&language=en&search=blue%20collar&page_size=30",
          "gender=male&language=en&search=foreman&page_size=30",
          "gender=male&language=en&search=midwestern&page_size=30"],
 "linda": ["gender=female&age=middle_aged&accent=american&language=en&use_cases=conversational&page_size=40",
           "gender=female&language=en&search=corporate%20professional&page_size=30",
           "gender=female&language=en&search=hr%20manager&page_size=30",
           "gender=female&language=en&search=receptionist%20calm&page_size=30"]}
used = {"0hh7H4ZVAtaGpm1VZyEN","FmtiHEcHpocK7YiZwa46","CwhRBWXzGAHq8TQ4Fs17","pNInz6obpgDQGcFmaJgB","lCfIptVKzlPoj4vLmTLz","507tTFX0IPtqFzGd1CAL","XrExE9yKIg1WjnnlVkGX","cuTixVvCOWFxeH3oGE9m","pqHfZKP75CvOlQylNhV4","lFBWqzBMUNR1xG2cyvq0","m8AHWg36LJTQWKmfeGVv","wrHdxd5OU8KhX2yo1gWt"}
for role, ql in qs.items():
    seen = {}
    for q in ql:
        try: r = get("/shared-voices?" + q)
        except Exception as e: print("ERR", e); continue
        for v in r.get("voices", []):
            if v["voice_id"] not in used: seen.setdefault(v["voice_id"], v)
    rows = sorted(seen.values(), key=lambda v: -(v.get("usage_character_count_1y") or 0))
    print("==", role, len(rows))
    for v in rows[:28]:
        print(v["voice_id"], "|", v["name"][:45], "|", v.get("accent"), v.get("age"), v.get("descriptive"), "| 1y", (v.get("usage_character_count_1y") or 0)//1000000, "M |", (v.get("description") or "")[:110].replace("\n", " "))
